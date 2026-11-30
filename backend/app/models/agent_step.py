"""AgentStep model — tool-call trace for an investigation."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.investigation import Investigation

# JSONB on PostgreSQL; JSON on SQLite (tests).
JsonB = JSONB().with_variant(JSON, "sqlite")


class AgentStep(Base):
    """One step in the agent loop: reasoning, tool_call, tool_result, final."""

    __tablename__ = "agent_steps"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    investigation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # "reasoning" | "tool_call" | "tool_result" | "final" | "error"
    kind: Mapped[str] = mapped_column(String(32), nullable=False, default="reasoning")

    tool_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    arguments: Mapped[dict[str, Any] | None] = mapped_column(JsonB, nullable=True)  # tool call arguments
    result: Mapped[dict[str, Any] | list[Any] | str | None] = mapped_column(JsonB, nullable=True)  # tool result payload
    content: Mapped[str | None] = mapped_column(Text, nullable=True)  # free text / reasoning

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    investigation: Mapped[Investigation] = relationship(back_populates="steps")  # noqa: F821
