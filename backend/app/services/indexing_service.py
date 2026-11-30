"""Indexing pipeline: Rust gRPC chunks -> embeddings -> pgvector."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.embeddings import EmbeddingClient
from app.indexer.client import IndexerClient
from app.models.code_chunk import CodeChunk
from app.models.repository import Repository


class RepositoryNotFoundError(Exception):
    """Raised when the repository id does not exist."""


@dataclass
class IndexStats:
    repository_id: str
    files_scanned: int
    files_indexed: int
    chunks_indexed: int
    embeddings_generated: int


async def index_repository(
    session: AsyncSession,
    repository_id: uuid.UUID,
    indexer: IndexerClient,
    embedder: EmbeddingClient,
    embedding_batch_size: int = 64,
) -> IndexStats:
    """Index a registered repository.

    1. Call Rust `IndexRepo` gRPC to extract code chunks.
    2. Generate embeddings for each chunk (OpenAI-compatible).
    3. Replace stored `code_chunks` (with `embedding`) in pgvector.
    4. Mark repository `indexed`.
    """
    repo = (await session.execute(select(Repository).where(Repository.id == repository_id))).scalar_one_or_none()
    if repo is None:
        raise RepositoryNotFoundError(str(repository_id))

    repo.status = "indexing"
    await session.flush()

    repo_path = repo.local_path or repo.source

    result = await indexer.index_repo(repo_path, repo_id=str(repository_id))
    chunks = result.chunks

    # generate embeddings in batches
    embeddings: list[list[float] | None] = []
    for i in range(0, len(chunks), embedding_batch_size):
        batch = chunks[i : i + embedding_batch_size]
        if batch:
            vectors = await embedder.embed([c.content for c in batch])
            embeddings.extend(vectors)
    embeddings_generated = len(embeddings)

    # replace existing chunks for this repository
    await session.execute(delete(CodeChunk).where(CodeChunk.repository_id == repository_id))

    for chunk, vector in zip(chunks, embeddings + [None] * (len(chunks) - len(embeddings)), strict=False):
        session.add(
            CodeChunk(
                repository_id=repository_id,
                file_path=chunk.file_path,
                language=chunk.language or None,
                kind=chunk.kind or "block",
                name=chunk.name or None,
                symbol=chunk.symbol or None,
                start_line=int(chunk.start_line),
                end_line=int(chunk.end_line),
                content=chunk.content,
                embedding=list(vector) if vector is not None else None,
            )
        )

    repo.status = "indexed"
    await session.commit()

    return IndexStats(
        repository_id=str(repository_id),
        files_scanned=result.files_scanned,
        files_indexed=result.files_indexed,
        chunks_indexed=len(chunks),
        embeddings_generated=embeddings_generated,
    )
