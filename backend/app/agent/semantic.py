"""Semantic search over `code_chunks` using pgvector."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.embeddings import EmbeddingClient
from app.models.code_chunk import CodeChunk


@dataclass
class SemanticHit:
    file_path: str
    symbol: str
    kind: str
    start_line: int
    end_line: int
    content: str
    score: float  # cosine similarity (1 = identical); None-safe -> 0.0


async def semantic_search(
    session: AsyncSession,
    repository_id: uuid.UUID,
    query: str,
    embedder: EmbeddingClient,
    top_k: int = 5,
) -> list[SemanticHit]:
    """Embed `query`, return top-k nearest code chunks (pgvector cosine distance)."""
    if not query.strip():
        return []
    qvec = (await embedder.embed([query]))[0]

    stmt = (
        select(CodeChunk, CodeChunk.embedding.cosine_distance(qvec).label("distance"))
        .where(CodeChunk.repository_id == repository_id)
        .where(CodeChunk.embedding.isnot(None))
        .order_by(CodeChunk.embedding.cosine_distance(qvec))
        .limit(max(1, top_k))
    )
    rows = (await session.execute(stmt)).all()

    hits: list[SemanticHit] = []
    for chunk, distance in rows:
        sim = 1.0 - float(distance) if distance is not None else 0.0
        hits.append(
            SemanticHit(
                file_path=chunk.file_path,
                symbol=chunk.symbol or chunk.name or "",
                kind=chunk.kind,
                start_line=chunk.start_line,
                end_line=chunk.end_line,
                content=chunk.content,
                score=sim,
            )
        )
    return hits
