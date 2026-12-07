import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

# Load environment variables from .env
load_dotenv(BASE_DIR / ".env")


class Config:
    """Base application configuration."""

    # Application settings
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-ppw-pagerank-2026")
    DEBUG = os.getenv("FLASK_DEBUG", "1") in ("1", "True", "true")

    # MySQL Database configuration
    DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT = os.getenv("DB_PORT", "3306")
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "ppw_pagerank")

    # SQLAlchemy Database URI (PyMySQL driver)
    SQLALCHEMY_DATABASE_URI = (
        f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_recycle": 280,
        "pool_pre_ping": True,
        "pool_size": 10,
        "max_overflow": 20,
    }

    # Web Crawler settings
    DEFAULT_START_URL = os.getenv("DEFAULT_START_URL", "https://trunojoyo.ac.id/")
    DEFAULT_MAX_PAGES = int(os.getenv("DEFAULT_MAX_PAGES", "300"))
    REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "15"))
    REQUEST_DELAY_SECONDS = float(os.getenv("REQUEST_DELAY_SECONDS", "0.5"))
    USER_AGENT = os.getenv(
        "USER_AGENT",
        "Mozilla/5.0 (compatible; PPWCrawlerBot/1.0; +https://trunojoyo.ac.id)",
    )

    # PageRank Algorithm settings
    DEFAULT_DAMPING_FACTOR = float(os.getenv("DEFAULT_DAMPING_FACTOR", "0.85"))
    DEFAULT_MAX_ITERATIONS = int(os.getenv("DEFAULT_MAX_ITERATIONS", "100"))
    DEFAULT_TOLERANCE = float(os.getenv("DEFAULT_TOLERANCE", "1e-6"))

    # Logging directory
    LOGS_DIR = BASE_DIR / "logs"
