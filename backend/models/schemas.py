"""Validated data contracts shared by screening services and persistence."""

from datetime import datetime, timezone
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)


NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
ScoreValue = Annotated[float, Field(ge=0, le=100)]


def utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class ContractModel(BaseModel):
    """Base class that rejects unknown fields to catch contract mistakes."""

    model_config = ConfigDict(extra="forbid")


class JobDescription(ContractModel):
    """Job details used to evaluate one batch of candidate resumes."""

    title: str | None = None
    company: str | None = None
    description: NonEmptyText
    required_skills: list[NonEmptyText] = Field(default_factory=list)
    preferred_skills: list[NonEmptyText] = Field(default_factory=list)
    minimum_years_experience: float | None = Field(default=None, ge=0, le=80)


class CandidateResumeInfo(ContractModel):
    """Contact and profile details extracted from a candidate resume."""

    candidate_id: NonEmptyText
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    current_title: str | None = None
    location: str | None = None
    years_experience: float | None = Field(default=None, ge=0, le=80)
    education: list[NonEmptyText] = Field(default_factory=list)
    summary: str | None = None

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        """Apply a basic format check without requiring a validation dependency."""
        if value is None:
            return None
        value = value.strip()
        if not value or "@" not in value or value.startswith("@") or value.endswith("@"):
            raise ValueError("email must be a valid email-like address")
        return value


class ExperienceEntry(ContractModel):
    """A concise role or project record; deliberately contains no source text."""

    title: str | None = None
    organization: str | None = None
    duration_months: int | None = Field(default=None, ge=0, le=1200)
    relevant_skills: list[NonEmptyText] = Field(default_factory=list)
    achievements: list[NonEmptyText] = Field(default_factory=list)


class ExtractedSkillsAndExperience(ContractModel):
    """Structured resume facts retained for comparison and explainability."""

    skills: list[NonEmptyText] = Field(default_factory=list)
    relevant_skills: list[NonEmptyText] = Field(default_factory=list)
    additional_skills: list[NonEmptyText] = Field(default_factory=list)
    skill_evidence: dict[str, NonEmptyText] = Field(default_factory=dict)
    relevant_experience: list[ExperienceEntry] = Field(default_factory=list)
    total_years_experience: float | None = Field(default=None, ge=0, le=80)
    certifications: list[NonEmptyText] = Field(default_factory=list)
    education: list[NonEmptyText] = Field(default_factory=list)


class RequiredSkillMatch(ContractModel):
    """Evidence-based status for one required job skill."""

    skill: NonEmptyText
    status: Annotated[str, Field(pattern="^(Matched|Partially matched|Missing)$")]
    evidence: str | None = None


class ScoreBreakdown(ContractModel):
    """Component scores and evidence used to explain an overall match."""

    overall_score: ScoreValue
    skills_score: ScoreValue = 0
    experience_score: ScoreValue = 0
    education_score: ScoreValue = 0
    required_qualifications_score: ScoreValue = 0
    preferred_qualifications_score: ScoreValue = 0
    explanations: list[NonEmptyText] = Field(default_factory=list)
    matched_requirements: list[NonEmptyText] = Field(default_factory=list)
    missing_requirements: list[NonEmptyText] = Field(default_factory=list)
    evidence: list[NonEmptyText] = Field(default_factory=list)


class CandidateScreeningReport(ContractModel):
    """One candidate's structured screening outcome, excluding resume text."""

    candidate: CandidateResumeInfo
    extracted: ExtractedSkillsAndExperience = Field(default_factory=ExtractedSkillsAndExperience)
    score: ScoreBreakdown
    required_skill_matches: list[RequiredSkillMatch] = Field(default_factory=list)
    rank: int = Field(ge=1)
    strengths: list[NonEmptyText] = Field(default_factory=list)
    gaps: list[NonEmptyText] = Field(default_factory=list)
    explanation: str | None = None
    screened_at: datetime = Field(default_factory=utc_now)


class ScreeningResult(ContractModel):
    """Completed screening session and its ranked candidate reports."""

    screening_id: NonEmptyText
    job_description: JobDescription
    candidates: list[CandidateScreeningReport] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def validate_candidate_uniqueness(self) -> "ScreeningResult":
        """Prevent ambiguous candidate and rank keys within a stored session."""
        candidate_ids = [item.candidate.candidate_id for item in self.candidates]
        ranks = [item.rank for item in self.candidates]
        if len(candidate_ids) != len(set(candidate_ids)):
            raise ValueError("candidate_id values must be unique within a screening")
        if len(ranks) != len(set(ranks)):
            raise ValueError("candidate ranks must be unique within a screening")
        return self


class ScreeningHistory(ContractModel):
    """Compact history entry for a previously completed screening session."""

    screening_id: NonEmptyText
    job_title: str | None = None
    company: str | None = None
    candidate_count: int = Field(ge=0)
    average_score: ScoreValue | None = None
    top_score: ScoreValue | None = None
    created_at: datetime = Field(default_factory=utc_now)
