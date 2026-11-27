from docx import Document

from extractor.text_cleaner import normalize_text


def extract_docx_text(path: str) -> dict:
    try:
        document = Document(path)
    except Exception as exc:
        raise ValueError(f"Unable to read DOCX: {exc}") from exc

    parts = []
    for paragraph in document.paragraphs:
        value = paragraph.text.strip()
        if value:
            parts.append(value)

    for table in document.tables:
        for row in table.rows:
            values = [cell.text.strip() for cell in row.cells]
            values = [value for value in values if value]
            if values:
                parts.append(" | ".join(values))

    return {
        "text": normalize_text("\n".join(parts)),
        "method": "python-docx",
        "warnings": [],
    }
