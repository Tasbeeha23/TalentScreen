"""Tests for in-memory resume and job-description document ingestion."""

import pytest

from backend.services.document_parser import (
    DocumentErrorCode,
    DocumentParseError,
    extract_job_description_text,
    extract_resume_text,
    normalize_text,
    parse_document,
)


def test_extract_pdf_resume(synthetic_pdf: bytes) -> None:
    text = extract_resume_text("resume.pdf", synthetic_pdf)
    assert "Synthetic Applicant" in text
    assert "Skills: Python and data analysis" in text


def test_extract_docx_job_description(synthetic_docx: bytes) -> None:
    text = extract_job_description_text("role.docx", synthetic_docx)
    assert "Synthetic Applicant" in text
    assert "Skills: Python and data analysis" in text


def test_parse_result_identifies_file_type(synthetic_pdf: bytes) -> None:
    result = parse_document("resume.PDF", synthetic_pdf)
    assert result.file_type == "pdf"


def test_unsupported_extension_has_structured_error() -> None:
    with pytest.raises(DocumentParseError) as caught:
        parse_document("resume.txt", b"synthetic")
    assert caught.value.code is DocumentErrorCode.UNSUPPORTED_EXTENSION
    assert caught.value.as_dict()["code"] == "unsupported_extension"


def test_empty_file_rejected() -> None:
    with pytest.raises(DocumentParseError) as caught:
        parse_document("resume.pdf", b"")
    assert caught.value.code is DocumentErrorCode.EMPTY_FILE


def test_oversized_file_rejected_before_parsing(synthetic_pdf: bytes) -> None:
    with pytest.raises(DocumentParseError) as caught:
        parse_document("resume.pdf", synthetic_pdf, max_file_size_bytes=len(synthetic_pdf) - 1)
    assert caught.value.code is DocumentErrorCode.FILE_TOO_LARGE


@pytest.mark.parametrize(
    ("filename", "content"),
    [("broken.pdf", b"not a pdf"), ("broken.docx", b"not a docx")],
)
def test_malformed_documents_return_structured_error(filename: str, content: bytes) -> None:
    with pytest.raises(DocumentParseError) as caught:
        parse_document(filename, content)
    assert caught.value.code in {
        DocumentErrorCode.CORRUPTED_DOCUMENT,
        DocumentErrorCode.UNREADABLE_DOCUMENT,
    }
    assert caught.value.message


def test_normalize_text_preserves_paragraphs_and_collapses_whitespace() -> None:
    assert normalize_text("  Skills:\tPython   \n\n\n Experience:  4 years \t\n") == (
        "Skills: Python\n\nExperience: 4 years"
    )


def test_document_with_no_extractable_text_is_rejected() -> None:
    # A valid but empty PDF is distinct from a zero-byte upload.
    from io import BytesIO
    from reportlab.pdfgen import canvas

    output = BytesIO()
    canvas.Canvas(output).save()
    with pytest.raises(DocumentParseError) as caught:
        parse_document("empty-content.pdf", output.getvalue())
    assert caught.value.code is DocumentErrorCode.EMPTY_DOCUMENT
