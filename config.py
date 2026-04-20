"""Load settings from environment. Copy .env.example to .env and fill in values."""

from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass


def _env(key: str, default: str | None = None) -> str:
    val = os.environ.get(key, default)
    return val if val is not None else ""


DATABASE_CONFIG = {
    "host": _env("DB_HOST", "localhost"),
    "database": _env("DB_NAME", "postgres"),
    "user": _env("DB_USER", "postgres"),
    "password": _env("DB_PASSWORD", ""),
    "port": int(_env("DB_PORT", "5432")),
}

API_CONFIG = {
    "base_url": _env("API_BASE_URL", "https://api.example.com").rstrip("/"),
    "api_key": _env("API_KEY", ""),
}

EMAIL_CONFIG = {
    "smtp_server": _env("SMTP_SERVER", "localhost"),
    "smtp_port": int(_env("SMTP_PORT", "587")),
    "username": _env("SMTP_USERNAME", ""),
    "password": _env("SMTP_PASSWORD", ""),
    "sender": _env("EMAIL_SENDER", ""),
    "recipient": _env("EMAIL_RECIPIENT", ""),
}

FTP_CONFIG = {
    "host": _env("FTP_HOST", "localhost"),
    "port": int(_env("FTP_PORT", "21")),
    "username": _env("FTP_USERNAME", ""),
    "password": _env("FTP_PASSWORD", ""),
}

LOG_DIR = Path(_env("LOG_DIR", "logs"))
DATA_DIR = Path(_env("DATA_DIR", "data"))

REQUEST_TIMEOUT_SEC = float(_env("REQUEST_TIMEOUT_SEC", "30"))
FTP_TIMEOUT_SEC = int(_env("FTP_TIMEOUT_SEC", "60"))
