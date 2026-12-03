from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import DATA_DIR, UPLOAD_DIR, settings


SQLITE_BUSY_TIMEOUT_MS = 5000


class Base(DeclarativeBase):
    pass


engine_options: dict[str, object] = {"pool_pre_ping": True}
if settings.database_url.startswith("sqlite"):
    engine_options["connect_args"] = {"check_same_thread": False}

engine = create_engine(settings.database_url, **engine_options)

if settings.database_url.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def _configure_sqlite_connection(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute(f"PRAGMA busy_timeout={SQLITE_BUSY_TIMEOUT_MS}")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    from . import models  # noqa: F401

    if settings.database_url.startswith("sqlite"):
        with engine.connect() as connection:
            connection.exec_driver_sql("PRAGMA journal_mode=WAL")
    Base.metadata.create_all(bind=engine)
    if settings.database_url.startswith("sqlite"):
        _migrate_sqlite_schema()


def _migrate_sqlite_schema() -> None:
    """Apply additive SQLite migrations without deleting existing local data."""
    with engine.begin() as connection:
        migrations = {
            "users": {
                "grades": "ALTER TABLE users ADD COLUMN grades JSON NOT NULL DEFAULT '[]'",
            },
            "assignments": {
                "target_grades": (
                    "ALTER TABLE assignments "
                    "ADD COLUMN target_grades JSON NOT NULL DEFAULT '[]'"
                ),
            },
            "announcements": {
                "target_grades": (
                    "ALTER TABLE announcements "
                    "ADD COLUMN target_grades JSON NOT NULL DEFAULT '[]'"
                ),
            },
        }
        for table_name, columns in migrations.items():
            existing_columns = {
                row[1]
                for row in connection.exec_driver_sql(
                    f"PRAGMA table_info({table_name})"
                ).fetchall()
            }
            for column_name, statement in columns.items():
                if existing_columns and column_name not in existing_columns:
                    connection.exec_driver_sql(statement)
