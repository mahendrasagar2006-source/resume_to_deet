import re

from werkzeug.utils import secure_filename

import config


SIGNATURES = {
    ".pdf": lambda head: head.startswith(b"%PDF-"),
    ".docx": lambda head: head.startswith(b"PK\x03\x04"),
    ".png": lambda head: head.startswith(b"\x89PNG\r\n\x1a\n"),
    ".jpg": lambda head: head.startswith(b"\xff\xd8\xff"),
    ".jpeg": lambda head: head.startswith(b"\xff\xd8\xff"),
}


def validate_upload(file_storage) -> str:
    filename = file_storage.filename or ""
    extension = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in config.ALLOWED_EXTENSIONS:
        raise ValueError("Only PDF, DOCX, PNG, JPG and JPEG files are allowed.")

    mime_type = (file_storage.mimetype or "").lower()
    if mime_type and mime_type not in config.ALLOWED_MIME_TYPES and mime_type != "application/octet-stream":
        raise ValueError("The uploaded file MIME type does not match an accepted resume format.")

    file_storage.stream.seek(0, 2)
    size = file_storage.stream.tell()
    file_storage.stream.seek(0)
    if size == 0:
        raise ValueError("The uploaded file is empty.")
    if size > config.MAX_UPLOAD_BYTES:
        raise ValueError("The uploaded file is too large.")

    head = file_storage.stream.read(8)
    file_storage.stream.seek(0)
    if not SIGNATURES[extension](head):
        raise ValueError("The uploaded file content does not match its extension.")

    safe_name = secure_filename(filename) or f"resume{extension}"
    if not safe_name.lower().endswith(extension):
        safe_name += extension
    return safe_name


def is_safe_extension(filename: str) -> bool:
    return bool(re.search(r"\.(pdf|docx|png|jpe?g)$", filename or "", re.I))
