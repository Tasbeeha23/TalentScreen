"""Orchestrate privacy-safe resume screening, ranking, and persistence."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Sequence
from uuid import uuid4

from backend.database import save_screening_result
from backend.models import (
    CandidateScreeningReport,
    JobDescription,
    ScreeningResult,
    ScoreBreakdown,
)
from backend.models.schemas import RequiredSkillMatch
from backend.services.document_parser import DocumentParseError, parse_document
from backend.services.gemini_service import GeminiAPIError, GeminiResponseError, GeminiService
from backend.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class ResumeDocument:
    """An uploaded document kept in memory for the duration of screening."""

    filename: str
    content: bytes | bytearray | BinaryIO | str | Path
    candidate_id: str | None = None


@dataclass(frozen=True)
class ScreeningFailure:
    """Safe per-document failure metadata; contains no source content."""

    candidate_id: str
    filename: str
    error: str


@dataclass(frozen=True)
class ScreeningOutcome:
    """The completed screening and any documents that could not be evaluated."""

    result: ScreeningResult
    failures: tuple[ScreeningFailure, ...]


class ScreeningService:
    """Coordinate parsing, structured AI analysis, ranking, and SQLite storage."""

    # Weights sum to 1.0; only job-related model scores contribute to ranking.
    _WEIGHTS = {
        "skills_score": 0.40,
        "experience_score": 0.25,
        "education_score": 0.10,
        "required_qualifications_score": 0.15,
        "preferred_qualifications_score": 0.10,
    }

    def __init__(self, *, gemini: GeminiService | None = None, db_path: str | Path | None = None):
        self._gemini = gemini or GeminiService()
        self._db_path = db_path

    @classmethod
    def _deterministic_score(cls, breakdown: ScoreBreakdown) -> float:
        score = sum(getattr(breakdown, name) * weight for name, weight in cls._WEIGHTS.items())
        return round(score, 2)

    @staticmethod
    def _skill_key(value: str) -> str:
        return " ".join("".join(ch.lower() if ch.isalnum() else " " for ch in value).split())

    @classmethod
    def _classify_skills(cls, extracted, job):
        """Classify skills with literal evidence and conservative word overlap."""
        evidence_by_key = {cls._skill_key(k): v for k, v in extracted.skill_evidence.items()}
        skills = list(dict.fromkeys(extracted.skills))
        matches = []
        for required in job.required_skills:
            key = cls._skill_key(required)
            required_words = set(key.split())
            exact = next((s for s in skills if cls._skill_key(s) == key), None)
            partial = next((s for s in skills if required_words and set(cls._skill_key(s).split()) & required_words), None)
            chosen = exact or partial
            evidence = evidence_by_key.get(cls._skill_key(chosen)) if chosen else None
            status = "Matched" if exact and evidence else "Partially matched" if chosen and evidence else "Missing"
            matches.append(RequiredSkillMatch(skill=required, status=status, evidence=evidence))

        # Relevance requires an explicit skill phrase or meaningful word overlap
        # with role criteria; unrelated extracted skills remain on the profile.
        criteria = [*job.required_skills, *job.preferred_skills]
        criterion_words = {w for phrase in [*criteria, job.title or "", job.description] for w in cls._skill_key(phrase).split() if len(w) > 2}
        relevant, additional = [], []
        for skill in skills:
            words = {w for w in cls._skill_key(skill).split() if len(w) > 2}
            (relevant if cls._skill_key(skill) in {cls._skill_key(c) for c in criteria} or bool(words & criterion_words) else additional).append(skill)
        updated = extracted.model_copy(update={"relevant_skills": relevant, "additional_skills": additional})
        return updated, matches

    def screen(
        self,
        job_description: JobDescription,
        documents: Sequence[ResumeDocument],
        *,
        screening_id: str | None = None,
    ) -> ScreeningOutcome:
        """Screen documents independently, rank successful reports, and persist.

        The caller may provide an ID per document. Otherwise a stable ID is
        derived from its position in this batch. Parsed resume text is passed to
        Gemini and discarded; it is never included in returned or stored data.
        """
        if not isinstance(job_description, JobDescription):
            job_description = JobDescription.model_validate(job_description)
        session_id = screening_id or str(uuid4())
        reports: list[CandidateScreeningReport] = []
        failures: list[ScreeningFailure] = []
        seen_ids: set[str] = set()

        for index, document in enumerate(documents, start=1):
            candidate_id = document.candidate_id or f"candidate-{index:04d}"
            if candidate_id in seen_ids:
                failures.append(ScreeningFailure(candidate_id, document.filename, "duplicate_candidate_id"))
                continue
            seen_ids.add(candidate_id)
            try:
                parsed = parse_document(document.filename, document.content)
                candidate, extracted = self._gemini.extract_candidate(candidate_id, parsed.text)
                extracted, skill_matches = self._classify_skills(extracted, job_description)
                score = self._gemini.evaluate_candidate(candidate, extracted, job_description)
                if skill_matches:
                    skill_score = round(100 * sum(1 if m.status == "Matched" else 0.5 if m.status == "Partially matched" else 0 for m in skill_matches) / len(skill_matches), 2)
                    score = score.model_copy(update={"skills_score": skill_score})
                score = score.model_copy(update={"overall_score": self._deterministic_score(score)})
                reports.append(
                    CandidateScreeningReport(
                        candidate=candidate,
                        extracted=extracted,
                        score=score,
                        required_skill_matches=skill_matches,
                        rank=1,
                        strengths=score.matched_requirements,
                        gaps=score.missing_requirements,
                        explanation=" ".join(score.explanations) or None,
                    )
                )
            except DocumentParseError as exc:
                failures.append(ScreeningFailure(candidate_id, document.filename, exc.code.value))
            except (Exception,) as exc:
                # Gemini, model validation, and document-specific failures are isolated.
                failures.append(ScreeningFailure(candidate_id, document.filename, self._safe_error(exc)))
                if isinstance(exc, GeminiAPIError):
                    logger.warning(
                        "Resume screening failed (%s, cause=%s, category=%s, status_code=%s)",
                        type(exc).__name__,
                        exc.cause_type,
                        exc.category,
                        exc.status_code if exc.status_code is not None else "unavailable",
                    )
                else:
                    logger.warning("Resume screening failed (%s)", type(exc).__name__)

        # Stable final tie-break: candidate_id ascending. Never rank on identity fields.
        reports.sort(key=lambda item: (-item.score.overall_score, item.candidate.candidate_id))
        ranked = [report.model_copy(update={"rank": rank}) for rank, report in enumerate(reports, 1)]
        result = ScreeningResult(
            screening_id=session_id,
            job_description=job_description,
            candidates=ranked,
        )
        save_screening_result(result, self._db_path)
        return ScreeningOutcome(result=result, failures=tuple(failures))

    @staticmethod
    def _safe_error(error: Exception) -> str:
        if isinstance(error, GeminiResponseError):
            return "invalid_model_response"
        # Do not expose exception text, which can include candidate or resume data.
        return "screening_service_error"
