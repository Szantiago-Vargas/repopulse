"""Evaluation runs read endpoint."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.eval_run import EvalRun

router = APIRouter(prefix="/eval-runs", tags=["eval"])


class EvalRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    dataset_version: str | None = None
    model: str | None = None
    total: int
    passed: int
    failed: int
    pass_rate: float | None = None
    metrics: dict[str, Any] | None = None
    results: list[Any] | dict[str, Any] | None = None
    created_at: datetime


@router.get("", response_model=list[EvalRunRead])
async def list_eval_runs(session: AsyncSession = Depends(get_db)) -> list[EvalRunRead]:
    """List evaluation runs (most recent first)."""
    rows = (await session.execute(select(EvalRun).order_by(EvalRun.created_at.desc()))).scalars().all()
    return [EvalRunRead.model_validate(r) for r in rows]
