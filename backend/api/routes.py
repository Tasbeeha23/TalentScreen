"""HTTP endpoints for resume screening and report history."""

from __future__ import annotations

import json
from pathlib import PurePath
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import ValidationError

from backend import config
from backend.database import get_screening_history, get_screening_result
from backend.models import JobDescription
from backend.services.screening_service import (
    ResumeDocument,
    ScreeningOutcome,
    ScreeningService,
)

router = APIRouter()


def get_screening_service() -> ScreeningService:
    """Dependency seam for replacing screening in API tests."""
    return ScreeningService()


def get_history_repository():
    """Dependency seam for history list queries."""
    return get_screening_history


def get_report_repository():
    """Dependency seam for report queries."""
    return get_screening_result


@router.post("/screen")
async def screen_resumes(
    job_description: Annotated[str, Form(...)],
    files: Annotated[list[UploadFile], File(...)],
    service: Annotated[ScreeningService, Depends(get_screening_service)],
) -> dict:
    """Screen multiple uploaded PDF/DOCX resumes against a JSON job description."""
    try:
        job = JobDescription.model_validate(json.loads(job_description))
    except (json.JSONDecodeError, ValidationError, TypeError):
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_job_description", "message": "Provide a valid job description."},
        ) from None

    if not files:
        raise HTTPException(status_code=422, detail={"code": "no_files", "message": "Upload at least one resume."})
    if len(files) > config.MAX_UPLOAD_FILES:
        raise HTTPException(
            status_code=413,
            detail={"code": "too_many_files", "message": f"Upload no more than {config.MAX_UPLOAD_FILES} files."},
        )

    documents: list[ResumeDocument] = []
    for upload in files:
        filename = PurePath(upload.filename or "upload").name
        # Read at most one byte beyond the configured limit. The service's
        # parser reports an oversized document as a per-file failure.
        content = await upload.read(config.MAX_FILE_SIZE_BYTES + 1)
        documents.append(ResumeDocument(filename=filename, content=content))
        await upload.close()

    try:
        outcome: ScreeningOutcome = service.screen(job, documents)
    except Exception:
        # Do not forward/log exception text: it can contain document content.
        raise HTTPException(
            status_code=503,
            detail={"code": "screening_unavailable", "message": "Screening could not be completed."},
        ) from None
    return {
        "result": outcome.result.model_dump(mode="json"),
        "failures": [failure.__dict__ for failure in outcome.failures],
    }


@router.get("/history")
def history(
    repository: Annotated[object, Depends(get_history_repository)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    """Return one page of compact screening history."""
    return {
        "items": [item.model_dump(mode="json") for item in repository(limit=limit, offset=offset)],
        "limit": limit,
        "offset": offset,
    }


@router.get("/history/{session_id}")
def screening_report(
    session_id: str,
    repository: Annotated[object, Depends(get_report_repository)],
) -> dict:
    """Return a full structured screening report."""
    result = repository(session_id)
    if result is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "report_not_found", "message": "Screening report was not found."},
        )
    return result.model_dump(mode="json")


@router.get("/health")
def health() -> dict[str, str]:
    """Report process health without requiring Gemini credentials."""
    return {"status": "ok"}
