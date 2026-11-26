"""Screening orchestration tests with mocked Gemini calls."""

import sqlite3

import pytest

from backend.database import get_screening_result
from backend.models import (
    CandidateResumeInfo,
    ExtractedSkillsAndExperience,
    JobDescription,
    ScoreBreakdown,
)
from backend.services.gemini_service import GeminiAPIError
from backend.services.screening_service import ResumeDocument, ScreeningService


class FakeGemini:
    def __init__(self, *, failed_ids=(), scores=None):
        self.failed_ids = set(failed_ids)
        self.scores = scores or {}
        self.extractions = []

    def extract_candidate(self, candidate_id, parsed_resume_text):
        assert "Synthetic" in parsed_resume_text
        self.extractions.append(candidate_id)
        if candidate_id in self.failed_ids:
            raise RuntimeError("private candidate text")
        return CandidateResumeInfo(candidate_id=candidate_id), ExtractedSkillsAndExperience(
            skills=["Python", "Cooking"], skill_evidence={"Python": "Built tools in Python"}
        )

    def evaluate_candidate(self, candidate, extracted, job):
        return ScoreBreakdown(
            overall_score=99,  # orchestration recalculates this from component scores
            skills_score=self.scores.get(candidate.candidate_id, 80),
            experience_score=80,
            education_score=80,
            required_qualifications_score=80,
            preferred_qualifications_score=80,
            evidence=["Python is listed in extracted skills."],
        )


def pdf(content=b"Synthetic resume"):
    # Use the existing fixture maker without introducing real candidate data.
    from io import BytesIO
    from reportlab.pdfgen import canvas

    output = BytesIO()
    page = canvas.Canvas(output)
    page.drawString(72, 720, content.decode())
    page.save()
    return output.getvalue()


@pytest.fixture
def job():
    return JobDescription(description="Build software with Python", required_skills=["Python"])


def test_successful_multi_resume_screening_ranks_and_persists(job, tmp_path):
    db = tmp_path / "screening.sqlite3"
    gemini = FakeGemini(scores={"alpha": 90, "beta": 60})
    outcome = ScreeningService(gemini=gemini, db_path=db).screen(
        job,
        [ResumeDocument("a.pdf", pdf(), "alpha"), ResumeDocument("b.pdf", pdf(), "beta")],
        screening_id="screen-1",
    )
    assert [item.candidate.candidate_id for item in outcome.result.candidates] == ["alpha", "beta"]
    assert [item.rank for item in outcome.result.candidates] == [1, 2]
    # Required-skill matching replaces the model's skills score with 100 here;
    # the other four component scores are 80, yielding 0.4*100 + 0.6*80.
    assert outcome.result.candidates[0].score.overall_score == pytest.approx(88.0)
    assert outcome.failures == ()
    assert get_screening_result("screen-1", db) == outcome.result


def test_equal_scores_use_candidate_id_for_deterministic_ties(job, tmp_path):
    outcome = ScreeningService(gemini=FakeGemini(), db_path=tmp_path / "db").screen(
        job,
        [ResumeDocument("z.pdf", pdf(), "zeta"), ResumeDocument("a.pdf", pdf(), "alpha")],
        screening_id="ties",
    )
    assert [(item.candidate.candidate_id, item.rank) for item in outcome.result.candidates] == [
        ("alpha", 1), ("zeta", 2)
    ]


def test_invalid_resume_is_reported_and_other_resume_completes(job, tmp_path):
    outcome = ScreeningService(gemini=FakeGemini(), db_path=tmp_path / "db").screen(
        job,
        [ResumeDocument("bad.txt", b"not supported", "bad"), ResumeDocument("ok.pdf", pdf(), "good")],
    )
    assert [item.candidate.candidate_id for item in outcome.result.candidates] == ["good"]
    assert outcome.failures[0].error == "unsupported_extension"


def test_gemini_failure_does_not_expose_error_or_abort(job, tmp_path):
    outcome = ScreeningService(gemini=FakeGemini(failed_ids={"bad"}), db_path=tmp_path / "db").screen(
        job,
        [ResumeDocument("bad.pdf", pdf(), "bad"), ResumeDocument("ok.pdf", pdf(), "good")],
    )
    assert len(outcome.result.candidates) == 1
    assert outcome.failures[0].error == "screening_service_error"
    assert "private" not in repr(outcome.failures)


def test_gemini_api_diagnostic_log_has_safe_class_category_and_status(job, tmp_path, caplog):
    class FailingGemini(FakeGemini):
        def extract_candidate(self, candidate_id, parsed_resume_text):
            raise GeminiAPIError(
                cause_type="APIError", category="quota_or_rate_limit", status_code=429
            )

    outcome = ScreeningService(gemini=FailingGemini(), db_path=tmp_path / "db").screen(
        job, [ResumeDocument("synthetic.pdf", pdf(), "candidate")]
    )
    assert outcome.result.candidates == []
    assert outcome.failures[0].error == "screening_service_error"
    assert "GeminiAPIError" in caplog.text
    assert "cause=APIError" in caplog.text
    assert "category=quota_or_rate_limit" in caplog.text
    assert "status_code=429" in caplog.text
    assert "candidate" not in caplog.text
    assert "Synthetic" not in caplog.text


def test_partial_failures_persist_successful_reports_only(job, tmp_path):
    db = tmp_path / "db"
    outcome = ScreeningService(gemini=FakeGemini(failed_ids={"bad"}), db_path=db).screen(
        job,
        [ResumeDocument("bad.pdf", pdf(), "bad"), ResumeDocument("ok.pdf", pdf(), "good")],
        screening_id="partial",
    )
    restored = get_screening_result("partial", db)
    assert len(outcome.failures) == 1
    assert restored is not None and [c.candidate.candidate_id for c in restored.candidates] == ["good"]


@pytest.mark.parametrize("value", [-1, 101])
def test_gemini_invalid_score_is_isolated(job, tmp_path, value):
    class InvalidScoreGemini(FakeGemini):
        def evaluate_candidate(self, candidate, extracted, job):
            return ScoreBreakdown(overall_score=50, skills_score=value)

    outcome = ScreeningService(gemini=InvalidScoreGemini(), db_path=tmp_path / f"db-{value}").screen(
        job, [ResumeDocument("ok.pdf", pdf(), "bad-score")]
    )
    assert outcome.result.candidates == []
    assert outcome.failures[0].error == "screening_service_error"


def test_persisted_report_never_contains_full_resume_text(job, tmp_path):
    db = tmp_path / "db"
    marker = b"Synthetic private full resume body"
    ScreeningService(gemini=FakeGemini(), db_path=db).screen(
        job, [ResumeDocument("ok.pdf", pdf(marker), "candidate")], screening_id="private"
    )
    with sqlite3.connect(db) as connection:
        rows = connection.execute("SELECT report_json FROM candidate_screening_results").fetchall()
    assert marker.decode() not in rows[0][0]


def test_required_skills_are_all_classified_and_skills_score_uses_them(job, tmp_path):
    job.required_skills = ["Python", "SQL", "Kubernetes"]
    outcome = ScreeningService(gemini=FakeGemini(), db_path=tmp_path / "skill-db").screen(
        job, [ResumeDocument("ok.pdf", pdf(), "candidate")]
    )
    report = outcome.result.candidates[0]
    assert [(m.skill, m.status) for m in report.required_skill_matches] == [
        ("Python", "Matched"), ("SQL", "Missing"), ("Kubernetes", "Missing")
    ]
    assert report.required_skill_matches[0].evidence == "Built tools in Python"
    assert report.score.skills_score == pytest.approx(round(100 / 3, 2))
    assert report.extracted.relevant_skills == ["Python"]
    assert report.extracted.additional_skills == ["Cooking"]


def test_partial_skill_requires_resume_evidence(job, tmp_path):
    job.required_skills = ["SQL"]
    class PartialGemini(FakeGemini):
        def extract_candidate(self, candidate_id, parsed_resume_text):
            return CandidateResumeInfo(candidate_id=candidate_id), ExtractedSkillsAndExperience(
                skills=["SQL reporting"], skill_evidence={"SQL reporting": "Created SQL reports"}
            )
    report = ScreeningService(gemini=PartialGemini(), db_path=tmp_path / "partial-db").screen(
        job, [ResumeDocument("ok.pdf", pdf(), "candidate")]
    ).result.candidates[0]
    assert report.required_skill_matches[0].status == "Partially matched"
    assert report.required_skill_matches[0].evidence == "Created SQL reports"
