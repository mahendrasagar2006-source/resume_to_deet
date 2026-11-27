import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent

SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-this-in-production")

UPLOAD_FOLDER = BASE_DIR / os.getenv("UPLOAD_FOLDER", "uploads")
DB_PATH = BASE_DIR / os.getenv("DB_PATH", "database/profiles.db")

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".png", ".jpg", ".jpeg"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "image/png",
    "image/jpeg",
}
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))
MIN_PDF_TEXT_CHARS = int(os.getenv("MIN_PDF_TEXT_CHARS", "200"))

TRANSFORMER_MODEL = os.getenv("TRANSFORMER_MODEL", "dslim/bert-base-NER")
USE_TRANSFORMER = os.getenv("USE_TRANSFORMER", "1").lower() in {"1", "true", "yes"}
NER_CONFIDENCE_THRESHOLD = float(os.getenv("NER_CONFIDENCE_THRESHOLD", "0.65"))
NER_CHUNK_CHARS = int(os.getenv("NER_CHUNK_CHARS", "1200"))

TESSERACT_CMD = os.getenv("TESSERACT_CMD") or None
POPPLER_PATH = os.getenv("POPPLER_PATH") or None
OCR_DPI = int(os.getenv("OCR_DPI", "300"))

ENABLE_PERSISTENCE = os.getenv("ENABLE_PERSISTENCE", "0").lower() in {"1", "true", "yes"}
DEET_PORTAL_URL = os.getenv(
    "DEET_PORTAL_URL",
    "https://deet.telangana.gov.in/jobseeker-app/workspace/auth/signup/",
)

UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
