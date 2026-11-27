from pathlib import Path

import config
from extractor.docx_extractor import extract_docx_text
from extractor.ocr_extractor import extract_image_text
from extractor.pdf_extractor import extract_pdf_text
from extractor.text_cleaner import normalize_text


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}


def extract_text_from_file(path: str) -> dict:
    file_path = Path(path)
    suffix = file_path.suffix.lower()

    if suffix == ".pdf":
        result = extract_pdf_text(str(file_path))
    elif suffix == ".docx":
        result = extract_docx_text(str(file_path))
    elif suffix in IMAGE_EXTENSIONS:
        try:
            raw_text = extract_image_text(str(file_path))
        except Exception as exc:
            raise ValueError(f"OCR failed: {exc}") from exc
        result = {
            "text": normalize_text(raw_text),
            "method": "tesseract_ocr",
            "warnings": [],
        }
    else:
        raise ValueError(f"Unsupported file type: {suffix or 'unknown'}")

    result.setdefault("warnings", [])
    result["text"] = normalize_text(result.get("text", ""))
    if not result["text"].strip():
        result["warnings"].append("No readable text was found in the uploaded file.")
    return result
