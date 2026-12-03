"""PDF text extraction with PyMuPDF."""

from __future__ import annotations

import logging
from typing import Any

import pymupdf

from app.core.exceptions import DocumentExtractionError

logger = logging.getLogger(__name__)


def extract_text_from_pdf(content: bytes) -> str:
    """Extract readable text from PDF bytes, page by page."""
    try:
        document: Any = pymupdf.open(stream=content, filetype="pdf")
    except Exception as exc:
        logger.warning("PDF could not be opened: %s", exc)
        raise DocumentExtractionError(
            "The uploaded file could not be opened as a PDF."
        ) from exc

    try:
        pages = []
        for page_number, page in enumerate(document, start=1):
            page_text = page.get_text("text")
            if page_text.strip():
                pages.append(f"Page {page_number}\n{page_text}")
    finally:
        document.close()

    text = "\n\n".join(pages)
    if not text.strip():
        raise DocumentExtractionError(
            "No text was found in the PDF. It may be a scanned image."
        )
    return text
