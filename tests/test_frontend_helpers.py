"""Tests for frontend validation independent of Streamlit and FastAPI."""

from dataclasses import dataclass

from frontend.helpers import redact_contact_details, upload_validation


@dataclass
class Upload:
    name: str
    size: int


def test_upload_validation_accepts_supported_files_within_limits():
    uploads = [Upload("candidate.pdf", 100), Upload("profile.DOCX", 200)]
    assert upload_validation(uploads, max_files=2, max_file_size_bytes=200) == []


def test_upload_validation_reports_empty_batch_count_type_and_size():
    assert upload_validation([], max_files=3, max_file_size_bytes=100) == ["Upload at least one PDF or DOCX resume."]
    errors = upload_validation(
        [Upload("large.pdf", 101), Upload("notes.txt", 1)], max_files=1, max_file_size_bytes=100
    )
    assert len(errors) == 3
    assert "no more than 1" in errors[0]
    assert "notes.txt" in errors[1]
    assert "large.pdf" in errors[2]


def test_report_contact_redaction_covers_nested_default_report_text():
    report = {"candidate": {"email": "person@example.test", "phone": "+1 555 123 4567"},
              "score": {"evidence": ["Contact person@example.test at 555-123-4567"]}}
    cleaned = redact_contact_details(report)
    assert "person@example.test" not in repr(cleaned)
    assert "555 123 4567" not in repr(cleaned)
    assert "555-123-4567" not in repr(cleaned)
