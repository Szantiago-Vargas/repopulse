"""FastAPI application entrypoint."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import eval_runs, indexing, investigations, repositories
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="RepoPulse — AI Bug & Codebase Investigator with an Evaluation Harness.",
)

# CORS for the SvelteKit frontend
_origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(repositories.router)
app.include_router(indexing.router)
app.include_router(investigations.router)
app.include_router(eval_runs.router)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    """Liveness probe."""
    return {"status": "ok", "service": settings.app_name, "version": settings.app_version}


@app.get("/", tags=["health"])
async def root() -> dict[str, str]:
    """Root info."""
    return {"name": settings.app_name, "docs": "/docs", "health": "/health"}
