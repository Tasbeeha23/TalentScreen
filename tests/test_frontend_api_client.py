"""Frontend API client tests; all HTTP is mocked."""

import json

import httpx
import pytest

from frontend import api_client


def _mock(monkeypatch, response):
    calls = []
    def request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return response
    monkeypatch.setattr(api_client.httpx, "request", request)
    monkeypatch.setenv("API_BASE_URL", "http://screening.test/")
    return calls


def test_screen_resumes_posts_job_and_multipart_files(monkeypatch):
    response = httpx.Response(200, json={"result": {"screening_id": "s1"}, "failures": []})
    calls = _mock(monkeypatch, response)
    result = api_client.screen_resumes({"title": "Analyst", "description": "Role"}, [("a.pdf", b"pdf", "application/pdf")])
    method, url, kwargs = calls[0]
    assert result["result"]["screening_id"] == "s1"
    assert (method, url) == ("POST", "http://screening.test/screen")
    assert json.loads(kwargs["data"]["job_description"])["title"] == "Analyst"
    assert kwargs["files"][0][1][:2] == ("a.pdf", b"pdf")


def test_history_and_report_endpoints(monkeypatch):
    response = httpx.Response(200, json={"items": []})
    calls = _mock(monkeypatch, response)
    api_client.get_history(limit=10, offset=5)
    api_client.get_report("session-2")
    assert calls[0][1] == "http://screening.test/history"
    assert calls[0][2]["params"] == {"limit": 10, "offset": 5}
    assert calls[1][1] == "http://screening.test/history/session-2"


def test_api_errors_are_sanitized(monkeypatch):
    response = httpx.Response(503, json={"detail": {"message": "Screening could not be completed."}})
    _mock(monkeypatch, response)
    with pytest.raises(api_client.ApiError, match="Screening could not be completed") as error:
        api_client.get_history()
    assert error.value.status_code == 503


def test_connection_errors_do_not_leak_transport_details(monkeypatch):
    def fail(*args, **kwargs):
        raise httpx.ConnectError("secret host and payload")
    monkeypatch.setattr(api_client.httpx, "request", fail)
    with pytest.raises(api_client.ApiError, match="Could not connect") as error:
        api_client.get_history()
    assert "secret" not in str(error.value)


def test_invalid_error_body_and_report_id_are_handled_safely(monkeypatch):
    response = httpx.Response(500, content=b"not json", headers={"content-type": "application/json"})
    calls = _mock(monkeypatch, response)
    with pytest.raises(api_client.ApiError, match="could not complete"):
        api_client.get_report("session/with spaces")
    assert calls[0][1].endswith("/history/session%2Fwith%20spaces")


def test_safe_backend_url_hides_credentials_and_query(monkeypatch):
    monkeypatch.setenv("API_BASE_URL", "https://user:password@screening.test:9443/api?token=secret")
    assert api_client.safe_api_base_url() == "https://screening.test:9443/api"
