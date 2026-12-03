"""Settings. Override with environment variables (used by Docker Compose)."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


class Config:
    # Flask needs plain strings for template/static folders
    TEMPLATE_DIR = str(BASE_DIR / "templates")
    STATIC_DIR = str(BASE_DIR / "static")
    MUSIC_DIR = str(BASE_DIR / "music")

    DATABASE_URL = os.environ.get(
        "DATABASE_URL", "postgresql://music:music@localhost:5432/music"
    )
    DB_INIT_TIMEOUT = int(os.environ.get("DB_INIT_TIMEOUT", "30"))
    MAX_CONTENT_LENGTH = 100 * 1024 * 1024  # 100 MB per request
    METADATA_LIMIT = 200
    ALLOWED_EXTENSIONS = {
        "mp3", "wav", "ogg", "oga", "m4a", "aac", "flac", "webm", "opus",
    }
