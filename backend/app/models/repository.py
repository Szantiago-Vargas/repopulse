"""Repository model."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.code_chunk import CodeChunk
    from app.models.investigation import Investigation


class Repository(Base):
    """A registered source code repository (Git URL or local path)."""

    __tablename__ = "repositories"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    # repository URL or local filesystem path
    source: Mapped[str] = mapped_column(String(2048), nullable=False)
    # "git_url" | "local_path"
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="git_url")
    description: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    default_branch: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # where the working copy is cached locally, if any
    local_path: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    # "registered" | "indexing" | "indexed" | "error"
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="registered")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    chunks: Mapped[list[CodeChunk]] = relationship(back_populates="repository", cascade="all, delete-orphan")
    investigations: Mapped[list[Investigation]] = relationship(
        back_populates="repository", cascade="all, delete-orphan"
    )
