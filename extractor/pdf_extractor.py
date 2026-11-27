import re

import pdfplumber

import config
from extractor.ocr_extractor import extract_text_from_image_object
from extractor.text_cleaner import alphanumeric_count, normalize_text


def extract_pdf_text(path: str) -> dict:
    warnings = []
    page_texts = []
    try:
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                page_texts.append(page.extract_text() or "")
    except Exception as exc:
        raise ValueError(f"Unable to read PDF: {exc}") from exc

    direct_text = normalize_text("\n".join(page_texts))
    if alphanumeric_count(direct_text) >= config.MIN_PDF_TEXT_CHARS:
        return {
            "text": direct_text,
            "method": "pdfplumber",
            "warnings": warnings,
        }

    warnings.append("Digital PDF text was missing or insufficient; OCR fallback used.")
    try:
        from pdf2image import convert_from_path

        options = {"dpi": config.OCR_DPI}
        if config.POPPLER_PATH:
            options["poppler_path"] = config.POPPLER_PATH
        images = convert_from_path(path, **options)
        ocr_text = "\n".join(extract_text_from_image_object(image) for image in images)
    except Exception as exc:
        warnings.append(f"OCR fallback failed: {exc}")
        return {
            "text": direct_text,
            "method": "pdfplumber",
            "warnings": warnings,
        }

    return {
        "text": normalize_text(ocr_text),
        "method": "tesseract_ocr",
        "warnings": warnings,
    }


def pdf_has_usable_text(text: str) -> bool:
    return alphanumeric_count(text) >= config.MIN_PDF_TEXT_CHARS
