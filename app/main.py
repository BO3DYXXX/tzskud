"""FastAPI application entrypoint for TZ Studio."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import STATIC_DIR, ensure_directories
from app.database import init_db
from app.routers import cad, catalog, layout, profiles, projects
from app.seed import seed_all
from app.services.cad_service import ensure_sample_dxf_plans


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_directories()
    init_db()
    seed_all()
    ensure_sample_dxf_plans()
    yield


app = FastAPI(
    title="TZ Studio — Генератор ТЗ СКУД",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(catalog.router)
app.include_router(profiles.router)
app.include_router(layout.router)
app.include_router(cad.router)
app.include_router(projects.router)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))
