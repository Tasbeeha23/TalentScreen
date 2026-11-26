"""Pure frontend helpers that can be exercised without Streamlit or a backend."""

from pathlib import Path
import re
from typing import Protocol


class UploadedFileLike(Protocol):
    name: str
    size: int


def upload_validation(uploads: list[UploadedFileLike], *, max_files: int, max_file_size_bytes: int) -> list[str]:
    """Return safe, actionable upload validation messages for the UI."""
    errors: list[str] = []
    if not uploads:
        return ["Upload at least one PDF or DOCX resume."]
    if len(uploads) > max_files:
        errors.append(f"Upload no more than {max_files} files at a time.")
    invalid = [item.name for item in uploads if Path(item.name).suffix.lower() not in {".pdf", ".docx"}]
    if invalid:
        errors.append("Only PDF and DOCX files are supported: " + ", ".join(invalid))
    oversized = [item.name for item in uploads if item.size > max_file_size_bytes]
    if oversized:
        errors.append("These files exceed the per-file size limit: " + ", ".join(oversized))
    return errors


def redact_contact_details(value):
    """Redact email and phone patterns recursively from displayed report data."""
    if isinstance(value, dict):
        return {key: redact_contact_details(item) for key, item in value.items()}
    if isinstance(value, list):
        return [redact_contact_details(item) for item in value]
    if isinstance(value, str):
        value = re.sub(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", "[redacted]", value)
        return re.sub(r"(?<!\w)(?:\+?\d[\d ().-]{7,}\d)(?!\w)", "[redacted]", value)
    return value
