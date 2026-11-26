"""
Central configuration for the whole project.

Every setting lives here so there is ONE place to look. Values come from
environment variables (loaded from the .env file), never from hardcoded
strings in the source code.
"""
import math
import os
from pathlib import Path

from dotenv import load_dotenv

# Project root = the folder that contains the backend and frontend packages.
BASE_DIR = Path(__file__).resolve().parent.parent

# Read the .env file (if it exists) into environment variables.
load_dotenv(BASE_DIR / ".env")

# --- Paths ---
UPLOAD_DIR = BASE_DIR / "uploads"
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "screener.db"
_configured_db_path = os.getenv("DB_PATH", "").strip()
if _configured_db_path:
    configured_path = Path(_configured_db_path).expanduser()
    DB_PATH = configured_path if configured_path.is_absolute() else BASE_DIR / configured_path

# --- Gemini API ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()

# --- Backend address (used by the Streamlit frontend) ---
API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").strip()

# --- Upload rules ---
ALLOWED_EXTENSIONS = {".pdf", ".docx"}
try:
    MAX_FILE_SIZE_MB = float(os.getenv("MAX_FILE_SIZE_MB", "5"))
    if not math.isfinite(MAX_FILE_SIZE_MB) or MAX_FILE_SIZE_MB <= 0:
        raise ValueError("MAX_FILE_SIZE_MB must be a positive finite number")
except (TypeError, ValueError):
    MAX_FILE_SIZE_MB = 5.0
MAX_FILE_SIZE_BYTES = int(MAX_FILE_SIZE_MB * 1024 * 1024)
try:
    MAX_UPLOAD_FILES = max(1, int(os.getenv("MAX_UPLOAD_FILES", "20")))
except (TypeError, ValueError):
    MAX_UPLOAD_FILES = 20

# Comma-separated browser origins. Local development defaults are explicit;
# production deployments should set CORS_ORIGINS to their frontend origins.
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:8501,http://127.0.0.1:8501"
    ).split(",")
    if origin.strip()
]

# Placeholder text that .env.example ships with. If the key still equals this,
# the user forgot to replace it.
_PLACEHOLDER_KEYS = {"", "your-api-key-here"}


def api_key_is_configured() -> bool:
    """True only if a real-looking key is set. Never returns the key itself."""
    return GEMINI_API_KEY not in _PLACEHOLDER_KEYS


def ensure_directories() -> None:
    """Create the folders the app writes to, if they don't exist yet."""
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
