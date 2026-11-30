"""CodeChunk model — extracted code chunk with pgvector embedding."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.repository import Repository

# Dimension of the embedding vector. Kept in sync with `Settings.embedding_dim`.
EMBEDDING_DIM = 1536

# pgvector `vector` on PostgreSQL; JSON fallback for SQLite (tests).
EmbeddingType = Vector(EMBEDDING_DIM).with_variant(JSON, "sqlite")


class CodeChunk(Base):
    """A chunk/function of code extracted from a repository file."""

    __tablename__ = "code_chunks"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    repository_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    file_path: Mapped[str] = mapped_column(String(2048), nullable=False)
    language: Mapped[str | None] = mapped_column(String(64), nullable=True)
    kind: Mapped[str] = mapped_column(String(32), nullable=False, default="block")
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    symbol: Mapped[str | None] = mapped_column(String(512), nullable=True)
    start_line: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-based inclusive
    end_line: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-based inclusive
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)

    # pgvector embedding (NULL until embeddings are generated in Phase 4)
    embedding: Mapped[list[float] | None] = mapped_column(EmbeddingType, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    repository: Mapped[Repository] = relationship(back_populates="chunks")  # noqa: F821
