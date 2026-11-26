"""Synthetic document fixtures with no real candidate information."""

from io import BytesIO

import pytest
from docx import Document
from pypdf import PdfWriter
from pypdf.generic import (
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
    RectangleObject,
)


@pytest.fixture
def synthetic_pdf() -> bytes:
    output = BytesIO()
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)

    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    resources = DictionaryObject(
        {
            NameObject("/Font"): DictionaryObject(
                {NameObject("/F1"): writer._add_object(font)}
            )
        }
    )
    page[NameObject("/Resources")] = resources
    page[NameObject("/MediaBox")] = RectangleObject([0, 0, 612, 792])

    content = DecodedStreamObject()
    content.set_data(
        b"BT /F1 12 Tf 72 760 Td (Synthetic Applicant) Tj "
        b"0 -20 Td (Skills: Python and data analysis) Tj ET"
    )
    page[NameObject("/Contents")] = writer._add_object(content)
    writer.write(output)
    return output.getvalue()


@pytest.fixture
def synthetic_docx() -> bytes:
    output = BytesIO()
    document = Document()
    document.add_paragraph("Synthetic Applicant")
    document.add_paragraph("Skills: Python and data analysis")
    document.save(output)
    return output.getvalue()
