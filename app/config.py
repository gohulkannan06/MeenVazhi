import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if url:
        return url
    # Development fallback so the app runs before MySQL is installed.
    instance = BASE_DIR / "instance"
    instance.mkdir(exist_ok=True)
    return f"sqlite:///{instance / 'meenvazhi-dev.sqlite3'}"


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-not-secret")
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    JSON_AS_ASCII = False  # keep Tamil text readable in JSON responses
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024  # 8 MB uploads (sighting photos, photo identification)
    PHOTOID_MODEL_DIR = str(Path(__file__).resolve().parent.parent / "models")
    UPLOAD_DIR = BASE_DIR / "instance" / "uploads"  # outside /static: photos are shown to admins only
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "0") == "1"  # set 1 behind HTTPS


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    RATELIMIT_ENABLED = False
