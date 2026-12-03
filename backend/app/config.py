from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"
UPLOAD_DIR = BACKEND_DIR / "uploads"
load_dotenv(BACKEND_DIR / ".env")


def _default_database_url() -> str:
    database_path = DATA_DIR / "classwork.db"
    return f"sqlite:///{database_path.as_posix()}"


def _cors_origins() -> tuple[str, ...]:
    raw_origins = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )
    return tuple(origin.strip() for origin in raw_origins.split(",") if origin.strip())


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=_default_database_url)
    jwt_secret: str = field(
        default_factory=lambda: os.getenv(
            "JWT_SECRET",
            "development-only-change-this-secret-before-deployment",
        )
    )
    access_token_expire_minutes: int = field(
        default_factory=lambda: int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "720"))
    )
    cors_origins: tuple[str, ...] = field(default_factory=_cors_origins)
    seed_demo: bool = field(
        default_factory=lambda: os.getenv("SEED_DEMO", "true").lower()
        in {"1", "true", "yes"}
    )


settings = Settings()
