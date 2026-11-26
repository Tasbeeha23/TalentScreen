"""Validation tests for the shared screening data contracts."""

import pytest
from pydantic import ValidationError

from backend.models import (
    CandidateResumeInfo,
    CandidateScreeningReport,
    ExtractedSkillsAndExperience,
    JobDescription,
    ScreeningResult,
    ScoreBreakdown,
)


def make_candidate(candidate_id: str = "candidate-001", rank: int = 1) -> CandidateScreeningReport:
    """Build a synthetic report without retaining source resume content."""
    return CandidateScreeningReport(
        candidate=CandidateResumeInfo(
            candidate_id=candidate_id,
            name="Synthetic Applicant",
            email="applicant@example.test",
            years_experience=4,
        ),
        extracted=ExtractedSkillsAndExperience(skills=["Python", "SQL"]),
        score=ScoreBreakdown(
            overall_score=82,
            skills_score=90,
            experience_score=75,
            explanations=["Relevant Python experience is documented."],
            matched_requirements=["Python"],
            missing_requirements=["Kubernetes"],
        ),
        rank=rank,
        strengths=["Python experience"],
        gaps=["No Kubernetes evidence"],
    )


def test_job_description_and_screening_defaults() -> None:
    job = JobDescription(description="Build reliable data services")
    result = ScreeningResult(
        screening_id="screen-001",
        job_description=job,
        candidates=[make_candidate()],
    )

    assert job.required_skills == []
    assert result.candidates[0].rank == 1
    assert result.created_at.tzinfo is not None


@pytest.mark.parametrize("score", [-0.1, 100.1])
def test_score_values_must_be_between_zero_and_one_hundred(score: float) -> None:
    with pytest.raises(ValidationError):
        ScoreBreakdown(overall_score=score)


def test_candidate_email_and_years_experience_are_validated() -> None:
    with pytest.raises(ValidationError):
        CandidateResumeInfo(candidate_id="candidate-001", email="not-an-email")
    with pytest.raises(ValidationError):
        CandidateResumeInfo(candidate_id="candidate-001", years_experience=-2)


def test_raw_resume_text_is_not_a_supported_candidate_field() -> None:
    with pytest.raises(ValidationError):
        CandidateResumeInfo(
            candidate_id="candidate-001",
            resume_text="synthetic full resume content",
        )


def test_screening_rejects_duplicate_candidate_ids_and_ranks() -> None:
    job = JobDescription(description="Synthetic role")
    with pytest.raises(ValidationError):
        ScreeningResult(
            screening_id="screen-001",
            job_description=job,
            candidates=[make_candidate("same", 1), make_candidate("same", 2)],
        )
    with pytest.raises(ValidationError):
        ScreeningResult(
            screening_id="screen-001",
            job_description=job,
            candidates=[make_candidate("first", 1), make_candidate("second", 1)],
        )
