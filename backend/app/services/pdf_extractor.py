import io
import logging
from dataclasses import dataclass
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image

logger = logging.getLogger(__name__)

_ocr_engine = None


class PDFExtractionError(Exception):
    """Raised when a PDF cannot be validated or extracted."""


@dataclass
class ExtractedPDFResult:
    text: str
    page_count: int
    extraction_method: str  # "pymupdf" | "ocr_rapidocr"
    character_count: int


def _get_rapidocr_engine():
    global _ocr_engine
    if _ocr_engine is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr_engine = RapidOCR()
    return _ocr_engine


def validate_pdf_bytes(content: bytes, max_size_mb: int) -> None:
    """Validate file size, non-empty payload, and PDF magic header."""
    if not content:
        raise PDFExtractionError("Uploaded file is empty (0 bytes).")

    max_bytes = max_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise PDFExtractionError(
            f"File size ({len(content) / (1024 * 1024):.2f} MB) exceeds the {max_size_mb} MB limit."
        )

    if not content[:1024].lstrip().startswith(b"%PDF-"):
        raise PDFExtractionError("Invalid file format. Only valid PDF files are supported.")


def _ocr_page_pixmap(pix: fitz.Pixmap) -> str:
    """Run RapidOCR on a rendered PDF page pixmap."""
    img_bytes = pix.tobytes("png")
    image = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    engine = _get_rapidocr_engine()
    result, _ = engine(image)
    if not result:
        return ""
    lines = [entry[1] for entry in result if len(entry) >= 2 and entry[1]]
    return "\n".join(lines)


def extract_text_from_pdf(file_path: Path, enable_ocr: bool = True) -> ExtractedPDFResult:
    """
    Extract text from all pages of a PDF using PyMuPDF.
    Falls back to RapidOCR on rendered pages if the PDF appears to be scanned.
    """
    try:
        doc = fitz.open(str(file_path))
    except Exception as exc:
        raise PDFExtractionError(f"Unable to open PDF file: {exc}") from exc

    try:
        page_count = len(doc)
        if page_count == 0:
            raise PDFExtractionError("PDF contains 0 pages.")

        page_texts: list[str] = []
        for page_index in range(page_count):
            page = doc.load_page(page_index)
            txt = (page.get_text("text") or "").strip()
            if txt:
                page_texts.append(txt)

        combined_text = "\n\n".join(page_texts).strip()
        extraction_method = "pymupdf"

        # If text is nearly empty, treat as a scanned PDF and attempt OCR
        if len(combined_text) < 40:
            if not enable_ocr:
                raise PDFExtractionError(
                    "No selectable text found in PDF (likely scanned) and OCR is disabled."
                )
            logger.info("Minimal selectable text (%d chars). Attempting OCR on %s", len(combined_text), file_path.name)
            ocr_pages: list[str] = []
            max_ocr_pages = min(page_count, 15)
            for page_index in range(max_ocr_pages):
                page = doc.load_page(page_index)
                pix = page.get_pixmap(dpi=200)
                try:
                    ocr_txt = _ocr_page_pixmap(pix).strip()
                    if ocr_txt:
                        ocr_pages.append(ocr_txt)
                except Exception as ocr_exc:
                    logger.warning("OCR failed on page %d: %s", page_index + 1, ocr_exc)

            ocr_combined = "\n\n".join(ocr_pages).strip()
            if len(ocr_combined) < 20:
                raise PDFExtractionError(
                    "PDF appears to be empty or unreadable even after OCR. Please upload a clearer PDF."
                )
            combined_text = ocr_combined
            extraction_method = "ocr_rapidocr"

        return ExtractedPDFResult(
            text=combined_text,
            page_count=page_count,
            extraction_method=extraction_method,
            character_count=len(combined_text),
        )
    finally:
        doc.close()
