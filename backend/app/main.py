from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import BACKEND_DIR, settings, validate_runtime_settings
from .database import SessionLocal, init_db
from .routes.auth import router as auth_router
from .routes.assignments import router as assignments_router
from .routes.classes import router as classes_router
from .routes.papers import router as papers_router
from .routes.announcements import router as announcements_router
from .routes.statistics import router as statistics_router
from .schemas import HealthResponse
from .seed import seed_demo_users


@asynccontextmanager
async def lifespan(_app: FastAPI):
    validate_runtime_settings()
    init_db()
    if settings.seed_demo:
        with SessionLocal() as db:
            seed_demo_users(db)
    yield


app = FastAPI(
    title="班课作业 API",
    description="Classwork Hub 班级作业与试卷管理后端",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


@app.get("/api/health", response_model=HealthResponse, tags=["系统"])
def health() -> HealthResponse:
    return HealthResponse()


app.include_router(auth_router, prefix="/api")
app.include_router(classes_router, prefix="/api")
app.include_router(assignments_router, prefix="/api")
app.include_router(papers_router, prefix="/api")
app.include_router(announcements_router, prefix="/api")
app.include_router(statistics_router, prefix="/api")


frontend_dist = Path(BACKEND_DIR).parent / "frontend" / "dist"
if frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
