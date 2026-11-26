"""Repository tests using temporary SQLite databases and synthetic reports."""

import sqlite3
import json

import pytest

from backend.database import (
    get_candidate_report,
    get_screening_history,
    get_screening_result,
    initialize_database,
    save_screening_result,
)
from backend.models import (
    CandidateResumeInfo,
    CandidateScreeningReport,
    JobDescription,
    ScreeningResult,
    ScoreBreakdown,
)


def make_result(screening_id: str = "screen-001") -> ScreeningResult:
    """Return a minimal synthetic screening result for persistence tests."""
    return ScreeningResult(
        screening_id=screening_id,
        job_description=JobDescription(
            title="Data Engineer",
            company="Example Co",
            description="Build data pipelines with Python and SQL.",
            required_skills=["Python", "SQL"],
        ),
        candidates=[
            CandidateScreeningReport(
                candidate=CandidateResumeInfo(
                    candidate_id="candidate-001",
                    name="Synthetic Applicant",
                    email="applicant@example.test",
                ),
                score=ScoreBreakdown(
                    overall_score=84,
                    skills_score=90,
                    experience_score=80,
                    explanations=["Synthetic evidence supports the required skills."],
                    evidence=["Python listed in skills"],
                ),
                rank=1,
                strengths=["Python"],
                gaps=["No cloud experience stated"],
            ),
            CandidateScreeningReport(
                candidate=CandidateResumeInfo(candidate_id="candidate-002"),
                score=ScoreBreakdown(overall_score=60),
                rank=2,
            ),
        ],
    )


def test_initialize_save_and_retrieve_history_and_reports(tmp_path) -> None:
    db_path = tmp_path / "nested" / "history.sqlite3"
    initialize_database(db_path)
    saved_history = save_screening_result(make_result(), db_path)

    history = get_screening_history(db_path=db_path)
    restored = get_screening_result("screen-001", db_path)
    candidate = get_candidate_report("screen-001", "candidate-001", db_path)

    assert db_path.exists()
    assert saved_history.candidate_count == 2
    assert saved_history.average_score == 72
    assert saved_history.top_score == 84
    assert len(history) == 1
    assert history[0].job_title == "Data Engineer"
    assert restored is not None
    assert [item.candidate.candidate_id for item in restored.candidates] == [
        "candidate-001",
        "candidate-002",
    ]
    assert candidate is not None
    assert candidate.score.overall_score == 84
    assert get_candidate_report("screen-001", "missing", db_path) is None
    assert get_screening_result("missing", db_path) is None


def test_database_persists_structured_data_but_not_full_resume_text(tmp_path) -> None:
    db_path = tmp_path / "history.sqlite3"
    save_screening_result(make_result(), db_path)

    with sqlite3.connect(db_path) as connection:
        session_columns = {row[1] for row in connection.execute("PRAGMA table_info(screening_sessions)")}
        candidate_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(candidate_screening_results)")
        }
        payload = connection.execute(
            "SELECT report_json FROM candidate_screening_results WHERE candidate_id = ?",
            ("candidate-001",),
        ).fetchone()[0]

    assert "resume_text" not in session_columns | candidate_columns
    assert "synthetic full resume content" not in payload
    report = json.loads(payload)
    assert report["score"]["overall_score"] == 84.0


def test_duplicate_session_save_is_rejected_without_partial_candidates(tmp_path) -> None:
    db_path = tmp_path / "history.sqlite3"
    save_screening_result(make_result(), db_path)

    with pytest.raises(sqlite3.IntegrityError):
        save_screening_result(make_result(), db_path)

    history = get_screening_history(db_path=db_path)
    assert len(history) == 1
    assert history[0].candidate_count == 2


@pytest.mark.parametrize("limit,offset", [(0, 0), (5, -1)])
def test_history_pagination_rejects_invalid_values(tmp_path, limit: int, offset: int) -> None:
    with pytest.raises(ValueError):
        get_screening_history(limit=limit, offset=offset, db_path=tmp_path / "db.sqlite3")
