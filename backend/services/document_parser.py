"""In-memory parsing and validation for uploaded resume and job documents."""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import BinaryIO

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from backend.config import ALLOWED_EXTENSIONS, MAX_FILE_SIZE_BYTES


class DocumentErrorCode(str, Enum):
    """Stable machine-readable reasons a document could not be parsed."""

    UNSUPPORTED_EXTENSION = "unsupported_extension"
    EMPTY_FILE = "empty_file"
    FILE_TOO_LARGE = "file_too_large"
    CORRUPTED_DOCUMENT = "corrupted_document"
    ENCRYPTED_DOCUMENT = "encrypted_document"
    EMPTY_DOCUMENT = "empty_document"
    UNREADABLE_DOCUMENT = "unreadable_document"


class DocumentParseError(ValueError):
    """A safe, structured document validation or parsing error."""

    def __init__(self, code: DocumentErrorCode, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)

    def as_dict(self) -> dict[str, str]:
        """Return a caller-friendly error payload without source content."""
        return {"code": self.code.value, "message": self.message}


@dataclass(frozen=True)
class ParsedDocument:
    """Normalized text extracted in memory; callers decide how long to retain it."""

    text: str
    file_type: str


def normalize_text(text: str) -> str:
    """Collapse excess whitespace while retaining paragraph and line structure."""
    normalized_lines = [re.sub(r"[\t\f\v ]+", " ", line).strip() for line in text.splitlines()]
    output: list[str] = []
    blank_pending = False
    for line in normalized_lines:
        if not line:
            blank_pending = bool(output)
            continue
        if blank_pending:
            output.append("")
            blank_pending = False
        output.append(line)
    return "\n".join(output).strip()


def _read_bytes(source: bytes | bytearray | BinaryIO | str | Path) -> bytes:
    if isinstance(source, (bytes, bytearray)):
        return bytes(source)
    if isinstance(source, (str, Path)):
        return Path(source).read_bytes()
    data = source.read()
    if not isinstance(data, (bytes, bytearray)):
        raise OSError("Document stream did not return bytes")
    return bytes(data)


def parse_document(
    filename: str,
    source: bytes | bytearray | BinaryIO | str | Path,
    *,
    max_file_size_bytes: int | None = None,
) -> ParsedDocument:
    """Validate and extract a PDF or DOCX from bytes, a stream, or a local path.

    The source is read and parsed in memory only. This function does not persist
    the original document or extracted text.
    """
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise DocumentParseError(
            DocumentErrorCode.UNSUPPORTED_EXTENSION,
            "Only PDF and DOCX documents are supported.",
        )

    try:
        content = _read_bytes(source)
    except (OSError, ValueError, TypeError) as exc:
        raise DocumentParseError(
            DocumentErrorCode.UNREADABLE_DOCUMENT, "The document could not be read."
        ) from exc

    if not content:
        raise DocumentParseError(DocumentErrorCode.EMPTY_FILE, "The uploaded file is empty.")

    limit = MAX_FILE_SIZE_BYTES if max_file_size_bytes is None else max_file_size_bytes
    if len(content) > limit:
        raise DocumentParseError(
            DocumentErrorCode.FILE_TOO_LARGE,
            f"The document exceeds the maximum size of {limit} bytes.",
        )

    try:
        if extension == ".pdf":
            reader = PdfReader(io.BytesIO(content), strict=True)
            if reader.is_encrypted:
                raise DocumentParseError(
                    DocumentErrorCode.ENCRYPTED_DOCUMENT,
                    "Encrypted PDF documents are not supported.",
                )
            extracted = "\n\n".join(page.extract_text() or "" for page in reader.pages)
        else:
            document = Document(io.BytesIO(content))
            extracted = "\n\n".join(paragraph.text for paragraph in document.paragraphs)
            # Include text in tables, which commonly contain resume sections.
            table_text = [
                "\n".join("\t".join(cell.text for cell in row.cells) for row in table.rows)
                for table in document.tables
            ]
            if table_text:
                extracted = "\n\n".join(part for part in (extracted, *table_text) if part)
    except DocumentParseError:
        raise
    except (PdfReadError, PackageNotFoundError, KeyError, ValueError, TypeError, OSError) as exc:
        raise DocumentParseError(
            DocumentErrorCode.CORRUPTED_DOCUMENT,
            "The document is malformed or corrupted and could not be parsed.",
        ) from exc
    except Exception as exc:
        # Third-party parsers can surface format-specific exceptions across versions.
        raise DocumentParseError(
            DocumentErrorCode.UNREADABLE_DOCUMENT,
            "The document could not be read. Check that it is a valid, unprotected PDF or DOCX.",
        ) from exc

    text = normalize_text(extracted)
    if not text:
        raise DocumentParseError(
            DocumentErrorCode.EMPTY_DOCUMENT,
            "No readable text was found in the document.",
        )
    return ParsedDocument(text=text, file_type=extension[1:])


def extract_resume_text(
    filename: str,
    source: bytes | bytearray | BinaryIO | str | Path,
    *,
    max_file_size_bytes: int | None = None,
) -> str:
    """Extract normalized resume text for immediate in-memory processing."""
    return parse_document(filename, source, max_file_size_bytes=max_file_size_bytes).text


def extract_job_description_text(
    filename: str,
    source: bytes | bytearray | BinaryIO | str | Path,
    *,
    max_file_size_bytes: int | None = None,
) -> str:
    """Extract normalized job-description text using the same safe pipeline."""
    return parse_document(filename, source, max_file_size_bytes=max_file_size_bytes).text
