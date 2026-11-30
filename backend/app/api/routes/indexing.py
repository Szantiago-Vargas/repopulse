"""Repository indexing endpoint."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.embeddings import EmbeddingClient, NoopEmbeddings, OpenAICompatibleEmbeddings
from app.core.config import get_settings
from app.core.database import get_db
from app.indexer.client import GrpcIndexerClient, IndexerClient
from app.services.indexing_service import IndexStats, RepositoryNotFoundError, index_repository

router = APIRouter(prefix="/repositories", tags=["indexing"])


def get_indexer() -> IndexerClient:
    """Construct the Rust gRPC indexer client (overridable in tests)."""
    return GrpcIndexerClient(get_settings().indexer_grpc_addr)


def get_embedder() -> EmbeddingClient:
    """Construct the OpenAI-compatible embeddings client (overridable in tests)."""
    s = get_settings()
    if not s.openai_api_key:
        return NoopEmbeddings(dim=s.embedding_dim)
    return OpenAICompatibleEmbeddings(
        base_url=s.openai_base_url, api_key=s.openai_api_key, model=s.openai_embedding_model
    )


@router.post("/{repo_id}/index", response_model=IndexStats)
async def index_repo(
    repo_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    indexer: IndexerClient = Depends(get_indexer),
    embedder: EmbeddingClient = Depends(get_embedder),
) -> IndexStats:
    """Index a registered repository: chunks -> embeddings -> pgvector."""
    try:
        return await index_repository(session, repo_id, indexer, embedder)
    except RepositoryNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="repository not found") from exc
