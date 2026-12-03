from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"
UPLOAD_DIR = BACKEND_DIR / "uploads"
DEFAULT_JWT_SECRET = "development-only-change-this-secret-before-deployment"
load_dotenv(BACKEND_DIR / ".env")


def _default_database_url() -> str:
    database_path = DATA_DIR / "classwork.db"
    return f"sqlite:///{database_path.as_posix()}"


def _database_url() -> str:
    return os.getenv("DATABASE_URL", _default_database_url())


def _cors_origins() -> tuple[str, ...]:
    raw_origins = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )
    return tuple(origin.strip() for origin in raw_origins.split(",") if origin.strip())


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=_database_url)
    jwt_secret: str = field(
        default_factory=lambda: os.getenv(
            "JWT_SECRET",
            DEFAULT_JWT_SECRET,
        )
    )
    environment: str = field(
        default_factory=lambda: os.getenv("ENVIRONMENT", "development").lower()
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


def validate_runtime_settings(current: Settings = settings) -> None:
    if current.environment not in {"production", "prod"}:
        return
    if (
        current.jwt_secret == DEFAULT_JWT_SECRET
        or len(current.jwt_secret.encode("utf-8")) < 32
    ):
        raise RuntimeError(
            "生产环境必须设置至少 32 字节的 JWT_SECRET"
        )
    if current.seed_demo:
        raise RuntimeError("生产环境必须设置 SEED_DEMO=false")
