"""Application settings. All secrets come from the .env file."""
import os
from urllib.parse import quote_plus

from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def build_database_uri():
    """Build the MySQL connection string from DATABASE_URL (cloud hosts) or the DB_* values in .env."""
    url = os.getenv("DATABASE_URL", "").strip()
    if url:
        for prefix in ("mysql://", "mysql+mysqlconnector://"):
            if url.startswith(prefix):
                url = "mysql+pymysql://" + url[len(prefix):]
        return url
    user = quote_plus(os.getenv("DB_USER", "root"))
    password = quote_plus(os.getenv("DB_PASSWORD", ""))
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "3306")
    name = os.getenv("DB_NAME", "careercraft")
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{name}?charset=utf8mb4"


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = build_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "pool_recycle": 280}
    # Cloud MySQL services (Aiven, TiDB Cloud, ...) require an encrypted connection.
    # Set DB_SSL_CA to the path of the CA certificate they give you.
    if os.getenv("DB_SSL_CA"):
        SQLALCHEMY_ENGINE_OPTIONS["connect_args"] = {"ssl": {"ca": os.getenv("DB_SSL_CA")}}

    # PRODUCTION=1 on the live website: HTTPS-only cookies and proxy headers are trusted.
    PRODUCTION = os.getenv("PRODUCTION", "0") == "1"

    # Sessions and cookies
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("PRODUCTION", "0") == "1"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8  # 8 hours
    WTF_CSRF_TIME_LIMIT = 60 * 60 * 8

    # Uploads: the whole request may not exceed 3 MB, the PDF itself 2 MB
    MAX_CONTENT_LENGTH = 3 * 1024 * 1024
    MAX_PDF_BYTES = 2 * 1024 * 1024
    MAX_PDF_PAGES = 10

    # AI (optional)
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
    AI_MODEL = os.getenv("AI_MODEL", "claude-sonnet-5-5").strip()

    CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "your-email@example.com")
    APP_NAME = "CareerCraft"
