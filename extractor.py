"""
Text extraction layer.

Strategy:
  PDF  → try pdfplumber (text layer) → fallback to Tesseract OCR
  DOCX → python-docx
  Image → Tesseract OCR directly
"""

from __future__ import annotations

import io
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------

def extract_pdf(data: bytes) -> tuple[str, bool]:
    """Return (text, ocr_used).

    First tries native text layer via pdfplumber.
    If the extracted text is too short (scanned PDF), falls back to OCR.
    """
    import pdfplumber

    text_parts: list[str] = []
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for page in pdf.pages:
                t = page.extract_text() or ""
                text_parts.append(t)
    except Exception as exc:
        logger.warning("pdfplumber failed: %s — falling back to OCR", exc)
        return _ocr_pdf(data), True

    full_text = "\n".join(text_parts).strip()

    # Heuristic: fewer than 100 chars per page → likely scanned
    pages = max(len(text_parts), 1)
    if len(full_text) < pages * 100:
        logger.info("Sparse text layer detected; switching to OCR")
        return _ocr_pdf(data), True

    return full_text, False


def _ocr_pdf(data: bytes) -> str:
    """Rasterise each PDF page and run Tesseract over it."""
    try:
        import fitz  # PyMuPDF
    except ImportError:
        raise RuntimeError(
            "PyMuPDF (fitz) is required for OCR on scanned PDFs. "
            "Install it with: pip install pymupdf"
        )

    import pytesseract
    from PIL import Image

    doc = fitz.open(stream=data, filetype="pdf")
    texts: list[str] = []
    for page in doc:
        # Render at 200 DPI (good balance of speed / accuracy)
        mat = fitz.Matrix(200 / 72, 200 / 72)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        page_text = pytesseract.image_to_string(img, config="--psm 6")
        texts.append(page_text)

    return "\n".join(texts)


# ---------------------------------------------------------------------------
# DOCX
# ---------------------------------------------------------------------------

def extract_docx(data: bytes) -> str:
    try:
        from docx import Document
    except ImportError:
        raise RuntimeError(
            "python-docx is required for DOCX support. "
            "Install it with: pip install python-docx"
        )

    doc = Document(io.BytesIO(data))
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    # Also grab table cells
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip():
                    paragraphs.append(cell.text.strip())
    return "\n".join(paragraphs)


# ---------------------------------------------------------------------------
# Image
# ---------------------------------------------------------------------------

def extract_image(data: bytes) -> str:
    import pytesseract
    from PIL import Image

    img = Image.open(io.BytesIO(data))
    # Convert to RGB to keep Tesseract happy
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    return pytesseract.image_to_string(img, config="--psm 6")


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

def extract_text(data: bytes, content_type: str) -> tuple[str, bool]:
    """Return (raw_text, ocr_used)."""
    if content_type == "application/pdf":
        return extract_pdf(data)
    if content_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        return extract_docx(data), False
    if content_type.startswith("image/"):
        return extract_image(data), True
    raise ValueError(f"Unsupported content type: {content_type}")
