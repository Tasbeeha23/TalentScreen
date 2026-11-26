"""Gemini service tests with fully mocked model responses."""

import json
from types import SimpleNamespace

import pytest

from backend import config
from backend.models import CandidateResumeInfo, ExtractedSkillsAndExperience, JobDescription, ScoreBreakdown
from backend.services.gemini_service import (
    GeminiAPIError,
    GeminiConfigurationError,
    GeminiResponseError,
    GeminiService,
    _classify_api_exception,
)


class FakeClient:
    def __init__(self, text=None, error=None):
        self.text = text
        self.error = error
        self.calls = []
        self.interactions = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return SimpleNamespace(output_text=self.text)


def test_service_initializes_without_key_and_errors_only_on_live_request(monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    monkeypatch.setattr(config, "api_key_is_configured", lambda: False)
    service = GeminiService()
    with pytest.raises(GeminiConfigurationError, match="Set GEMINI_API_KEY"):
        service.evaluate_candidate(
            CandidateResumeInfo(candidate_id="candidate-1"),
            ExtractedSkillsAndExperience(),
            JobDescription(description="Build data services"),
        )


def test_extract_candidate_returns_validated_models_and_structured_request():
    payload = {
        "candidate": {"candidate_id": "ignored", "current_title": "Data Engineer", "email": "candidate@example.test"},
        "extracted": {"skills": ["Python", "SQL"], "total_years_experience": 4},
    }
    client = FakeClient(json.dumps(payload))
    candidate, extracted = GeminiService(client=client).extract_candidate(
        "candidate-1", "Synthetic applicant. Python and SQL experience."
    )
    assert isinstance(candidate, CandidateResumeInfo)
    assert isinstance(extracted, ExtractedSkillsAndExperience)
    assert candidate.candidate_id == "candidate-1"
    assert extracted.skills == ["Python", "SQL"]
    request = client.calls[0]
    assert request["model"] == config.GEMINI_MODEL
    assert request["input"].startswith("Extract job-relevant")
    assert request["response_format"]["type"] == "text"
    assert request["response_format"]["mime_type"] == "application/json"
    assert request["response_format"]["schema"] == _schema_for_extraction()
    assert request["generation_config"] == {"temperature": 0}


def test_evaluate_candidate_returns_score_breakdown():
    client = FakeClient(json.dumps({"overall_score": 81, "skills_score": 90,
                                    "matched_requirements": ["Python"],
                                    "evidence": ["Python is listed as a skill."]}))
    result = GeminiService(client=client).evaluate_candidate(
        CandidateResumeInfo(candidate_id="candidate-1"),
        ExtractedSkillsAndExperience(skills=["Python"]),
        JobDescription(description="Build services", required_skills=["Python"]),
    )
    assert isinstance(result, ScoreBreakdown)
    assert result.overall_score == 81
    assert result.matched_requirements == ["Python"]
    assert client.calls[0]["response_format"]["schema"]["title"] == "ScoreBreakdown"


@pytest.mark.parametrize("workflow", ["extract", "evaluate"])
def test_interactions_request_matches_sdk_signature_for_structured_output(workflow):
    """The SDK takes sampling options in generation_config, not top-level."""
    class SignatureStrictClient:
        def __init__(self):
            self.interactions = self
            self.call = None

        def create(self, *, model, input, response_format, generation_config):
            self.call = {
                "model": model,
                "input": input,
                "response_format": response_format,
                "generation_config": generation_config,
            }
            output = (
                {
                    "candidate": {
                        "candidate_id": "candidate-1",
                        "name": None,
                        "email": None,
                        "phone": None,
                        "current_title": None,
                        "location": None,
                        "years_experience": None,
                        "education": [],
                        "summary": None,
                    },
                    "extracted": {
                        "skills": [],
                        "relevant_experience": [],
                        "total_years_experience": None,
                        "certifications": [],
                        "education": [],
                    },
                }
                if workflow == "extract"
                else {"overall_score": 75}
            )
            return SimpleNamespace(output_text=json.dumps(output))

    client = SignatureStrictClient()
    service = GeminiService(client=client)
    if workflow == "extract":
        service.extract_candidate("candidate-1", "Synthetic resume text")
        schema_title = "_CandidateExtraction"
    else:
        service.evaluate_candidate(
            CandidateResumeInfo(candidate_id="candidate-1"),
            ExtractedSkillsAndExperience(),
            JobDescription(description="Build services"),
        )
        schema_title = "ScoreBreakdown"

    assert client.call["generation_config"] == {"temperature": 0}
    assert client.call["response_format"]["type"] == "text"
    assert client.call["response_format"]["mime_type"] == "application/json"
    assert client.call["response_format"]["schema"]["title"] == schema_title


def _schema_for_extraction():
    from backend.services.gemini_service import _CandidateExtraction

    return _CandidateExtraction.model_json_schema()


@pytest.mark.parametrize("text", [None, "", "not json", '{"overall_score": 101}'])
def test_empty_malformed_or_invalid_model_output_is_a_response_error(text):
    service = GeminiService(client=FakeClient(text))
    with pytest.raises(GeminiResponseError):
        service.evaluate_candidate(
            CandidateResumeInfo(candidate_id="candidate-1"),
            ExtractedSkillsAndExperience(),
            JobDescription(description="Build services"),
        )


def test_interactions_response_output_text_is_parsed_and_validated():
    client = FakeClient(json.dumps({"overall_score": 73, "skills_score": 80}))
    result = GeminiService(client=client).evaluate_candidate(
        CandidateResumeInfo(candidate_id="candidate-1"),
        ExtractedSkillsAndExperience(),
        JobDescription(description="Build services"),
    )
    assert result.overall_score == 73


def test_legacy_text_response_property_is_not_used():
    class LegacyResponseClient:
        interactions = None

        class Interactions:
            @staticmethod
            def create(**kwargs):
                return SimpleNamespace(text='{"overall_score": 73}')

        interactions = Interactions()

    with pytest.raises(GeminiResponseError):
        GeminiService(client=LegacyResponseClient()).evaluate_candidate(
            CandidateResumeInfo(candidate_id="candidate-1"),
            ExtractedSkillsAndExperience(),
            JobDescription(description="Build services"),
        )


def test_sdk_failures_are_wrapped_without_exposing_raw_exception():
    service = GeminiService(client=FakeClient(error=RuntimeError("private request contents")))
    with pytest.raises(GeminiAPIError, match="Please try again") as error:
        service.evaluate_candidate(
            CandidateResumeInfo(candidate_id="candidate-1"),
            ExtractedSkillsAndExperience(),
            JobDescription(description="Build services"),
        )
    assert "private request contents" not in str(error.value)
    assert error.value.cause_type == "RuntimeError"
    assert error.value.category == "unknown"
    assert error.value.status_code is None


@pytest.mark.parametrize(
    ("code", "category"),
    [
        (400, "request_validation"),
        (401, "authentication_or_access"),
        (403, "authentication_or_access"),
        (404, "model_availability"),
        (429, "quota_or_rate_limit"),
        (503, "provider_service"),
    ],
)
def test_sdk_http_statuses_are_classified_without_inspecting_error_text(code, category):
    error = RuntimeError("private resume content; secret API key")
    error.code = code
    assert _classify_api_exception(error) == (category, code)


def test_transport_errors_are_classified_as_network_connectivity():
    import httpx

    category, status_code = _classify_api_exception(httpx.ConnectError("private endpoint data"))
    assert category == "network_connectivity"
    assert status_code is None
