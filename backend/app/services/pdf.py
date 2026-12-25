"""Reading text out of PDF files."""

import logging
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError

logger = logging.getLogger(__name__)


class PdfError(Exception):
    """The PDF can't be used. The message is shown to the user."""


def extract_pages(path: Path) -> list[str]:
    """Return the text of each page. pages[0] is page 1."""
    try:
        reader = PdfReader(path)
        if reader.is_encrypted and not reader.decrypt(""):
            raise PdfError("This PDF is password protected.")
        pages = [_clean(page.extract_text()) for page in reader.pages]
    except PyPdfError as exc:
        logger.warning("Unreadable PDF: %s", exc)
        raise PdfError("This file is not a readable PDF.") from exc
    if not any(pages):
        raise PdfError("No text found. Scanned PDFs are not supported.")
    return pages


def _clean(text: str) -> str:
    # PDFs break lines wherever the page was full, so line breaks carry no meaning.
    # Postgres can't store the NUL characters that some PDFs contain.
    return " ".join(text.replace("\x00", " ").split())
