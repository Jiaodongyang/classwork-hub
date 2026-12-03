from __future__ import annotations

from collections.abc import Callable, Generator
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base, get_db
import app.main as main_module
from app.main import app


SQLITE_BUSY_TIMEOUT_MS = 5000


@pytest.fixture(autouse=True)
def isolated_upload_dir(tmp_path, monkeypatch):
    import app.storage as storage

    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir()
    monkeypatch.setattr(storage, "UPLOAD_DIR", upload_dir)
    return upload_dir


@pytest.fixture()
def db_engine(tmp_path) -> Generator[Engine, None, None]:
    database_path = tmp_path / "test.db"
    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _configure_connection(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute(f"PRAGMA busy_timeout={SQLITE_BUSY_TIMEOUT_MS}")
        cursor.close()

    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA journal_mode=WAL")
    Base.metadata.create_all(bind=engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def client_factory(
    db_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[Callable[[], TestClient], None, None]:
    testing_session = sessionmaker(
        bind=db_engine,
        autoflush=False,
        expire_on_commit=False,
    )

    def override_get_db() -> Generator[Session, None, None]:
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(main_module, "init_db", lambda: None)
    monkeypatch.setattr(main_module, "SessionLocal", testing_session)
    monkeypatch.setattr(
        main_module,
        "settings",
        replace(main_module.settings, seed_demo=False),
    )

    def make_client() -> TestClient:
        return TestClient(app)

    yield make_client
    app.dependency_overrides.clear()


@pytest.fixture()
def client(
    client_factory: Callable[[], TestClient],
) -> Generator[TestClient, None, None]:
    with client_factory() as test_client:
        yield test_client


@pytest.fixture()
def teacher_payload() -> dict[str, str]:
    return {
        "phone": "13900000001",
        "password": "Teacher123",
        "name": "王老师",
        "role": "teacher",
        "grades": ["高一", "高二", "高三"],
    }


@pytest.fixture()
def student_payload() -> dict[str, str]:
    return {
        "phone": "13900000002",
        "password": "Student123",
        "name": "李同学",
        "role": "student",
        "grades": ["高二"],
    }
