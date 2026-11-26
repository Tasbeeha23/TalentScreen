"""Small HTTP client for the FastAPI screening endpoints."""

from __future__ import annotations

import json
import os
from typing import Any, Iterable
from urllib.parse import quote, urlsplit, urlunsplit

import httpx


class ApiError(Exception):
    """Safe API failure suitable for display in the frontend."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


def api_base_url() -> str:
    """Read the backend URL without requiring any model credentials."""
    return os.getenv("API_BASE_URL", "http://127.0.0.1:8000").strip().rstrip("/")


def safe_api_base_url() -> str:
    """Return the configured endpoint without embedded credentials or query data."""
    parsed = urlsplit(api_base_url())
    if not parsed.scheme or not parsed.hostname:
        return "Configured backend"
    host = f"[{parsed.hostname}]" if ":" in parsed.hostname else parsed.hostname
    if parsed.port:
        host = f"{host}:{parsed.port}"
    return urlunsplit((parsed.scheme, host, parsed.path.rstrip("/"), "", ""))


def _request(method: str, path: str, *, timeout: float = 120, **kwargs: Any) -> Any:
    try:
        response = httpx.request(method, f"{api_base_url()}{path}", timeout=timeout, **kwargs)
    except httpx.TimeoutException:
        raise ApiError("The screening service took too long to respond.") from None
    except httpx.RequestError:
        raise ApiError("Could not connect to the screening service. Check that the backend is running.") from None
    if response.is_error:
        try:
            body = response.json() if "application/json" in response.headers.get("content-type", "") else {}
        except ValueError:
            body = {}
        detail = body.get("detail", {}) if isinstance(body, dict) else {}
        message = detail.get("message") if isinstance(detail, dict) else None
        raise ApiError(message or "The screening service could not complete the request.", response.status_code)
    try:
        return response.json()
    except ValueError:
        raise ApiError("The screening service returned an invalid response.", response.status_code) from None


def screen_resumes(job: dict[str, Any], files: Iterable[tuple[str, bytes, str]]) -> dict[str, Any]:
    """Submit files through FastAPI; file tuples contain (name, bytes, MIME)."""
    multipart = [("files", (name, content, mime)) for name, content, mime in files]
    return _request("POST", "/screen", data={"job_description": json.dumps(job)}, files=multipart)


def get_history(limit: int = 50, offset: int = 0) -> dict[str, Any]:
    return _request("GET", "/history", params={"limit": limit, "offset": offset}, timeout=15)


def get_report(screening_id: str) -> dict[str, Any]:
    return _request("GET", f"/history/{quote(screening_id, safe='')}", timeout=20)
