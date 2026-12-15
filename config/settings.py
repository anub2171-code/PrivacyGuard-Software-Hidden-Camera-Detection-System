"""
config/settings.py
Central configuration module for PrivacyGuard.
Loads environment variables safely from .env and sets Flask, SQLAlchemy,
upload, security, and localization settings.
"""

import os
from datetime import timedelta
from dotenv import load_dotenv

# Base project directory (PrivacyGuard/)
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

# Load environment variables from .env if present
load_dotenv(os.path.join(BASE_DIR, ".env"))


def _build_database_uri() -> str:
    """Build SQLAlchemy database URI preferring explicit DATABASE_URL or MySQL."""
    explicit_url = os.environ.get("DATABASE_URL", "").strip()
    if explicit_url:
        return explicit_url

    host = os.environ.get("MYSQL_HOST", "127.0.0.1")
    port = os.environ.get("MYSQL_PORT", "3306")
    user = os.environ.get("MYSQL_USER", "root")
    password = os.environ.get("MYSQL_PASSWORD", "")
    db_name = os.environ.get("MYSQL_DATABASE", "privacyguard_db")
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{db_name}?charset=utf8mb4"


class Config:
    """Base Flask configuration for PrivacyGuard."""

    APP_NAME = "PrivacyGuard"
    APP_TITLE = "PrivacyGuard – Software-Based Hidden Camera Detection System"

    # Security & Sessions
    SECRET_KEY = os.environ.get("SECRET_KEY") or os.urandom(32).hex()
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "False").lower() == "true"
    REMEMBER_COOKIE_HTTPONLY = True

    # Database
    SQLALCHEMY_DATABASE_URI = _build_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
    }

    # File Uploads & PDF Reports
    UPLOAD_FOLDER = os.path.join(
        BASE_DIR, os.environ.get("UPLOAD_FOLDER", "uploaded_files")
    )
    REPORTS_FOLDER = os.path.join(
        BASE_DIR, os.environ.get("REPORTS_FOLDER", "pdf_reports/generated")
    )
    MAX_CONTENT_LENGTH = (
        int(os.environ.get("MAX_CONTENT_LENGTH_MB", "32")) * 1024 * 1024
    )
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "bmp"}

    # AI & Detection Settings
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()
    YOLO_MODEL_PATH = os.path.join(
        BASE_DIR, os.environ.get("YOLO_MODEL_PATH", "ai_models/weights/yolov8n.pt")
    )

    # Supported Languages
    SUPPORTED_LANGUAGES = {
        "en": "English",
        "hi": "हिन्दी (Hindi)",
        "mr": "मराठी (Marathi)",
        "ta": "தமிழ் (Tamil)",
        "te": "తెలుగు (Telugu)",
        "es": "Español (Spanish)",
        "fr": "Français (French)",
    }

    @staticmethod
    def ensure_directories():
        """Create required private storage directories if missing."""
        os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
        os.makedirs(Config.REPORTS_FOLDER, exist_ok=True)
