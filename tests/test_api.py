"""API contract tests using mocked services and repositories."""

import json
from types import SimpleNamespace

from fastapi.testclient import TestClient

from backend.api.app import app
from backend.api.routes import (
    get_history_repository,
    get_report_repository,
    get_screening_service,
)
from backend.models import (
    CandidateResumeInfo,
    CandidateScreeningReport,
    JobDescription,
    ScreeningHistory,
    ScreeningResult,
    ScoreBreakdown,
)


def _result() -> ScreeningResult:
    return ScreeningResult(
        screening_id="session-1",
        job_description=JobDescription(description="Build software"),
        candidates=[
            CandidateScreeningReport(
                candidate=CandidateResumeInfo(candidate_id="candidate-1"),
                score=ScoreBreakdown(overall_score=80),
                rank=1,
            )
        ],
    )


def test_health_does_not_need_gemini():
    assert TestClient(app).get("/health").json() == {"status": "ok"}


def test_screen_returns_result_and_safe_per_file_failures(synthetic_pdf):
    seen = {}

    class FakeService:
        def screen(self, job, documents):
            seen["job"] = job
            seen["documents"] = documents
            return SimpleNamespace(
                result=_result(),
                failures=(SimpleNamespace(candidate_id="candidate-2", filename="bad.pdf", error="corrupted_document"),),
            )

    app.dependency_overrides[get_screening_service] = lambda: FakeService()
    try:
        response = TestClient(app).post(
            "/screen",
            data={"job_description": json.dumps({"description": "Build software"})},
            files=[("files", ("resume.pdf", synthetic_pdf, "application/pdf"))],
        )
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    body = response.json()
    assert body["result"]["screening_id"] == "session-1"
    assert body["failures"][0]["error"] == "corrupted_document"
    assert "text" not in json.dumps(body).lower()
    assert seen["documents"][0].filename == "resume.pdf"


def test_screen_rejects_invalid_job_without_calling_service():
    response = TestClient(app).post(
        "/screen", data={"job_description": "not-json"},
        files=[("files", ("resume.pdf", b"x", "application/pdf"))],
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_job_description"


def test_history_is_paginated_and_report_lookup_handles_missing():
    app.dependency_overrides[get_history_repository] = lambda: lambda **kwargs: [
        ScreeningHistory(screening_id="session-1", candidate_count=1, average_score=80, top_score=80)
    ]
    app.dependency_overrides[get_report_repository] = lambda: lambda _session_id: None
    try:
        client = TestClient(app)
        page = client.get("/history?limit=10&offset=5")
        missing = client.get("/history/absent")
    finally:
        app.dependency_overrides.clear()
    assert page.status_code == 200
    assert page.json()["limit"] == 10 and page.json()["offset"] == 5
    assert page.json()["items"][0]["screening_id"] == "session-1"
    assert missing.status_code == 404
    assert missing.json()["detail"]["code"] == "report_not_found"


def test_report_lookup_returns_structured_result():
    app.dependency_overrides[get_report_repository] = lambda: lambda _session_id: _result()
    try:
        response = TestClient(app).get("/history/session-1")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json()["candidates"][0]["rank"] == 1
