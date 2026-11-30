"""Investigation model — one agent run for a bug report on a repository."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.agent_step import AgentStep
    from app.models.repository import Repository


class Investigation(Base):
    """An autonomous investigation: repository + bug report -> root cause + fix."""

    __tablename__ = "investigations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    repository_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str | None] = mapped_column(String(512), nullable=True)
    bug_report: Mapped[str] = mapped_column(Text, nullable=False)
    # "pending" | "running" | "completed" | "failed"
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")

    root_cause: Mapped[str | None] = mapped_column(Text, nullable=True)
    suggested_patch: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    repository: Mapped[Repository] = relationship(back_populates="investigations")  # noqa: F821
    steps: Mapped[list[AgentStep]] = relationship(back_populates="investigation", cascade="all, delete-orphan")  # noqa: F821
