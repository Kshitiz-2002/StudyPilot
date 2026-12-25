from pathlib import Path

import pytest

from app.services.pdf import PdfError, extract_pages
from tests.pdfs import make_pdf


def save(tmp_path: Path, content: bytes) -> Path:
    path = tmp_path / "test.pdf"
    path.write_bytes(content)
    return path


def test_each_page_keeps_its_own_text(tmp_path: Path) -> None:
    pages = extract_pages(save(tmp_path, make_pdf(["Agents learn (slowly).", "", "Rewards."])))
    # The empty page stays in the list, otherwise page 3 would be cited as page 2.
    assert pages == ["Agents learn (slowly).", "", "Rewards."]


def test_line_breaks_become_spaces(tmp_path: Path) -> None:
    long_text = " ".join(f"word{i}" for i in range(60))  # wraps over several lines in the PDF
    assert extract_pages(save(tmp_path, make_pdf([long_text]))) == [long_text]


def test_pdf_without_text_explains_why(tmp_path: Path) -> None:
    with pytest.raises(PdfError, match="Scanned"):
        extract_pages(save(tmp_path, make_pdf(["", ""])))


def test_broken_pdf_is_a_pdf_error(tmp_path: Path) -> None:
    with pytest.raises(PdfError, match="not a readable PDF"):
        extract_pages(save(tmp_path, b"%PDF-1.4 but then nonsense"))
