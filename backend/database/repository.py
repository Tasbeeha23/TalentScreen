"""SQLite persistence for screening sessions and structured candidate reports.

Only job metadata and validated screening results are stored. Original files and
full extracted resume text have no fields in the storage contract.
"""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from backend.config import DB_PATH
from backend.models import ScreeningHistory, ScreeningResult
from backend.models.schemas import CandidateScreeningReport


SCHEMA = """
CREATE TABLE IF NOT EXISTS screening_sessions (
    screening_id TEXT PRIMARY KEY,
    job_title TEXT,
    company TEXT,
    job_description_json TEXT NOT NULL,
    candidate_count INTEGER NOT NULL CHECK (candidate_count >= 0),
    average_score REAL CHECK (average_score IS NULL OR (average_score >= 0 AND average_score <= 100)),
    top_score REAL CHECK (top_score IS NULL OR (top_score >= 0 AND top_score <= 100)),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS candidate_screening_results (
    screening_id TEXT NOT NULL REFERENCES screening_sessions(screening_id) ON DELETE CASCADE,
    candidate_id TEXT NOT NULL,
    rank INTEGER NOT NULL CHECK (rank >= 1),
    overall_score REAL NOT NULL CHECK (overall_score >= 0 AND overall_score <= 100),
    report_json TEXT NOT NULL,
    screened_at TEXT NOT NULL,
    PRIMARY KEY (screening_id, candidate_id),
    UNIQUE (screening_id, rank)
);

CREATE INDEX IF NOT EXISTS idx_screening_sessions_created_at
    ON screening_sessions(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_candidate_results_screening_rank
    ON candidate_screening_results(screening_id, rank);
"""


@contextmanager
def get_connection(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection and always close it afterwards."""
    path = Path(db_path) if db_path is not None else DB_PATH
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path), timeout=10.0)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    try:
        yield connection
    finally:
        connection.close()


def initialize_database(db_path: str | Path | None = None) -> None:
    """Create the database tables and indexes if they do not already exist."""
    with get_connection(db_path) as connection:
        connection.executescript(SCHEMA)


def save_screening_result(
    result: ScreeningResult,
    db_path: str | Path | None = None,
) -> ScreeningHistory:
    """Atomically save one session and its candidate reports, returning history."""
    initialize_database(db_path)
    scores = [candidate.score.overall_score for candidate in result.candidates]
    average_score = sum(scores) / len(scores) if scores else None
    top_score = max(scores) if scores else None
    history = ScreeningHistory(
        screening_id=result.screening_id,
        job_title=result.job_description.title,
        company=result.job_description.company,
        candidate_count=len(result.candidates),
        average_score=average_score,
        top_score=top_score,
        created_at=result.created_at,
    )
    job_json = json.dumps(result.job_description.model_dump(mode="json"), ensure_ascii=False)

    with get_connection(db_path) as connection:
        with connection:
            connection.execute(
                """INSERT INTO screening_sessions
                   (screening_id, job_title, company, job_description_json,
                    candidate_count, average_score, top_score, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    result.screening_id,
                    result.job_description.title,
                    result.job_description.company,
                    job_json,
                    len(result.candidates),
                    average_score,
                    top_score,
                    result.created_at.isoformat(),
                ),
            )
            for candidate in result.candidates:
                report_json = json.dumps(candidate.model_dump(mode="json"), ensure_ascii=False)
                connection.execute(
                    """INSERT INTO candidate_screening_results
                       (screening_id, candidate_id, rank, overall_score, report_json, screened_at)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        result.screening_id,
                        candidate.candidate.candidate_id,
                        candidate.rank,
                        candidate.score.overall_score,
                        report_json,
                        candidate.screened_at.isoformat(),
                    ),
                )
    return history


def get_screening_history(
    limit: int = 50,
    offset: int = 0,
    db_path: str | Path | None = None,
) -> list[ScreeningHistory]:
    """Return compact screening history, newest first."""
    if limit < 1 or offset < 0:
        raise ValueError("limit must be positive and offset must be non-negative")
    initialize_database(db_path)
    with get_connection(db_path) as connection:
        rows = connection.execute(
            """SELECT screening_id, job_title, company, candidate_count,
                      average_score, top_score, created_at
               FROM screening_sessions ORDER BY created_at DESC, screening_id DESC
               LIMIT ? OFFSET ?""",
            (limit, offset),
        ).fetchall()
    return [ScreeningHistory.model_validate(dict(row)) for row in rows]


def get_screening_result(
    screening_id: str,
    db_path: str | Path | None = None,
) -> ScreeningResult | None:
    """Retrieve a complete structured result, or ``None`` if it is absent."""
    initialize_database(db_path)
    with get_connection(db_path) as connection:
        session = connection.execute(
            "SELECT * FROM screening_sessions WHERE screening_id = ?", (screening_id,)
        ).fetchone()
        if session is None:
            return None
        rows = connection.execute(
            """SELECT report_json FROM candidate_screening_results
               WHERE screening_id = ? ORDER BY rank""",
            (screening_id,),
        ).fetchall()

    payload = json.loads(session["job_description_json"])
    reports = [CandidateScreeningReport.model_validate_json(row["report_json"]) for row in rows]
    return ScreeningResult(
        screening_id=session["screening_id"],
        job_description=payload,
        candidates=reports,
        created_at=session["created_at"],
    )


def get_candidate_report(
    screening_id: str,
    candidate_id: str,
    db_path: str | Path | None = None,
) -> CandidateScreeningReport | None:
    """Retrieve one candidate report from a screening session."""
    initialize_database(db_path)
    with get_connection(db_path) as connection:
        row = connection.execute(
            """SELECT report_json FROM candidate_screening_results
               WHERE screening_id = ? AND candidate_id = ?""",
            (screening_id, candidate_id),
        ).fetchone()
    if row is None:
        return None
    return CandidateScreeningReport.model_validate_json(row["report_json"])
