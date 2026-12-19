"""
Stage 4G+: Medical Document Validation, PyMuPDF Extraction & Tesseract OCR.

- Validates file type by actual binary magic bytes + parser verification.
- Extracts readable text from PDFs via PyMuPDF without unnecessary OCR.
- Auto-detects Tesseract OCR executable (TESSERACT_CMD, PATH, or standard Windows paths).
- Falls back to Tesseract OCR (with Pillow preprocessing and confidence calculation)
  on scanned PDF pages and image uploads (PNG/JPG/JPEG).
- Handles missing Tesseract binary or low-quality scans gracefully without
  inventing any text.
"""

from __future__ import annotations

import io
import logging
import os
import re
import shutil
from pathlib import Path
from typing import List, Literal, Optional, Tuple

import pymupdf
import pytesseract
from PIL import Image, ImageFilter, ImageOps, UnidentifiedImageError

from app.core.config import get_settings
from app.schemas.documents import ExtractedPage

logger = logging.getLogger(__name__)

MIN_TEXT_CHARS_PER_PDF_PAGE = 40

DetectedFileType = Literal["application/pdf", "image/png", "image/jpeg"]

COMMON_WINDOWS_TESSERACT_PATHS = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
)


class DocumentValidationError(Exception):
    """Raised when an uploaded file is unsupported, empty, oversized, or corrupted."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _clean_extracted_text(text: str) -> str:
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text or "")
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def resolve_tesseract_cmd() -> Optional[str]:
    """Locate the Tesseract executable via settings, PATH, or common Windows install paths."""
    settings = get_settings()
    if settings.tesseract_cmd.strip():
        candidate = settings.tesseract_cmd.strip()
        if Path(candidate).exists():
            return candidate
        return candidate

    which_path = shutil.which("tesseract")
    if which_path:
        return which_path

    local_app = os.environ.get("LOCALAPPDATA", "")
    candidates = list(COMMON_WINDOWS_TESSERACT_PATHS)
    if local_app:
        candidates.extend(
            [
                str(Path(local_app) / "Programs" / "Tesseract-OCR" / "tesseract.exe"),
                str(Path(local_app) / "Tesseract-OCR" / "tesseract.exe"),
            ]
        )

    for path in candidates:
        if Path(path).is_file():
            return path

    return None


def validate_file_content(data: bytes, max_bytes: int) -> DetectedFileType:
    """Validate file size, magic bytes, and structural integrity."""
    if not data:
        raise DocumentValidationError("Uploaded file is empty.", status_code=400)
    if len(data) > max_bytes:
        raise DocumentValidationError(
            f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
            status_code=413,
        )

    if data.startswith(b"%PDF-"):
        try:
            doc = pymupdf.open(stream=data, filetype="pdf")
            if doc.page_count < 1:
                raise DocumentValidationError("PDF has no pages.", status_code=400)
            doc.close()
            return "application/pdf"
        except DocumentValidationError:
            raise
        except Exception as exc:
            raise DocumentValidationError(
                "Corrupted or unreadable PDF file.", status_code=400
            ) from exc

    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        try:
            with Image.open(io.BytesIO(data)) as img:
                img.verify()
            return "image/png"
        except (UnidentifiedImageError, Exception) as exc:
            raise DocumentValidationError(
                "Corrupted or unreadable PNG image.", status_code=400
            ) from exc

    if data.startswith(b"\xff\xd8\xff"):
        try:
            with Image.open(io.BytesIO(data)) as img:
                img.verify()
            return "image/jpeg"
        except (UnidentifiedImageError, Exception) as exc:
            raise DocumentValidationError(
                "Corrupted or unreadable JPEG image.", status_code=400
            ) from exc

    raise DocumentValidationError(
        "Unsupported file type. Only valid PDF, PNG, JPG, and JPEG files are allowed.",
        status_code=415,
    )


def _preprocess_for_ocr(image: Image.Image) -> Image.Image:
    """Upscale small images and apply grayscale + autocontrast + sharpen for OCR."""
    if image.width < 1200:
        scale = max(2, 1200 // max(1, image.width))
        image = image.resize(
            (image.width * scale, image.height * scale),
            Image.Resampling.LANCZOS,
        )
    gray = ImageOps.grayscale(image)
    contrasted = ImageOps.autocontrast(gray)
    return contrasted.filter(ImageFilter.SHARPEN)


def _run_tesseract_ocr(
    image_bytes: bytes,
) -> Tuple[str, Optional[float], Optional[str]]:
    """
    Run Tesseract OCR on image bytes, returning (text, mean_confidence, warning).
    Handles missing Tesseract binary gracefully without inventing text.
    """
    resolved = resolve_tesseract_cmd()
    if resolved:
        pytesseract.pytesseract.tesseract_cmd = resolved

    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            processed = _preprocess_for_ocr(img)
            raw = pytesseract.image_to_string(processed)
            cleaned = _clean_extracted_text(raw)

            mean_conf: Optional[float] = None
            try:
                data = pytesseract.image_to_data(
                    processed, output_type=pytesseract.Output.DICT
                )
                confs = [
                    float(c)
                    for c in (data.get("conf") or [])
                    if str(c).strip() not in ("", "-1") and float(c) >= 0
                ]
                if confs:
                    mean_conf = round(sum(confs) / len(confs), 1)
            except Exception:
                mean_conf = None

            if not cleaned:
                return (
                    "",
                    mean_conf,
                    "OCR completed, but no readable text was detected in the image.",
                )
            return cleaned, mean_conf, None
    except pytesseract.TesseractNotFoundError:
        logger.warning("Tesseract OCR binary not found on server.")
        return (
            "",
            None,
            "OCR engine (Tesseract) is not installed on the server; scanned text could not be extracted.",
        )
    except Exception as exc:
        logger.warning("OCR failed: %s", type(exc).__name__)
        return "", None, "OCR failed due to image quality or processing error."


def extract_document_pages(
    data: bytes, file_type: DetectedFileType
) -> List[ExtractedPage]:
    """
    Extract page-level text from PDFs (PyMuPDF text first, OCR fallback per page)
    and images (Tesseract OCR).
    """
    if file_type in ("image/png", "image/jpeg"):
        text, conf, warning = _run_tesseract_ocr(data)
        method: Literal["pdf_text", "ocr", "unavailable"] = (
            "unavailable"
            if warning and "not installed" in warning.lower() and not text
            else "ocr"
        )
        return [
            ExtractedPage(
                page_number=1,
                extraction_method=method,
                text=text,
                ocr_confidence=conf,
                warning=warning,
            )
        ]

    # PDF extraction via PyMuPDF
    pages: List[ExtractedPage] = []
    doc = pymupdf.open(stream=data, filetype="pdf")
    try:
        for idx in range(doc.page_count):
            page = doc.load_page(idx)
            raw_text = _clean_extracted_text(page.get_text("text"))
            if len(raw_text) >= MIN_TEXT_CHARS_PER_PDF_PAGE:
                pages.append(
                    ExtractedPage(
                        page_number=idx + 1,
                        extraction_method="pdf_text",
                        text=raw_text,
                    )
                )
            else:
                # Scanned or sparse page -> render and run OCR
                pix = page.get_pixmap(dpi=250)
                ocr_text, conf, warning = _run_tesseract_ocr(pix.tobytes("png"))
                combined = ocr_text or raw_text
                method = (
                    "unavailable"
                    if warning and "not installed" in warning.lower() and not combined
                    else ("ocr" if ocr_text else "pdf_text")
                )
                pages.append(
                    ExtractedPage(
                        page_number=idx + 1,
                        extraction_method=method,
                        text=combined,
                        ocr_confidence=conf if ocr_text else None,
                        warning=warning if not combined else None,
                    )
                )
    finally:
        doc.close()

    return pages
