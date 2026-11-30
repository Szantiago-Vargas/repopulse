"""Investigation endpoint streaming agent trace steps via Server-Sent Events."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.agent import AgentEvent
from app.agent.embeddings import EmbeddingClient
from app.agent.llm import LLMClient, OpenAICompatibleLLM
from app.api.routes.indexing import get_embedder, get_indexer
from app.core.config import get_settings
from app.core.database import get_db
from app.indexer.client import IndexerClient
from app.services.investigation_service import run_investigation

router = APIRouter(prefix="/investigations", tags=["investigations"])


class InvestigationCreate(BaseModel):
    repository_id: uuid.UUID
    bug_report: str = Field(min_length=1)
    title: str | None = None
    max_iterations: int = Field(default=12, ge=1, le=100)


def get_llm() -> LLMClient:
    """Construct the OpenAI-compatible LLM (overridable in tests)."""
    s = get_settings()
    return OpenAICompatibleLLM(base_url=s.openai_base_url, api_key=s.openai_api_key, model=s.openai_model)


def _sse(event: AgentEvent) -> str:
    payload = json.dumps(event.data, default=str)
    return f"event: {event.kind}\ndata: {payload}\n\n"


@router.post("", response_class=StreamingResponse)
async def create_investigation(
    payload: InvestigationCreate,
    session: AsyncSession = Depends(get_db),
    llm: LLMClient = Depends(get_llm),
    indexer: IndexerClient = Depends(get_indexer),
    embedder: EmbeddingClient = Depends(get_embedder),
) -> StreamingResponse:
    """Create an investigation and stream agent steps as Server-Sent Events."""

    async def stream() -> AsyncIterator[str]:
        async for event in run_investigation(
            session,
            payload.repository_id,
            payload.bug_report,
            llm,
            indexer,
            embedder,
            title=payload.title,
            max_iterations=payload.max_iterations,
        ):
            yield _sse(event)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )
