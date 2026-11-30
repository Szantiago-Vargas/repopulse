"""Investigation orchestration: run agent, persist trace, stream events."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.agent import Agent, AgentEvent
from app.agent.embeddings import EmbeddingClient
from app.agent.llm import LLMClient
from app.agent.tools import IndexerToolExecutor
from app.indexer.client import IndexerClient
from app.models.agent_step import AgentStep
from app.models.investigation import Investigation
from app.models.repository import Repository
from app.services.indexing_service import RepositoryNotFoundError


def _event_to_step(event: AgentEvent) -> dict[str, Any]:
    """Map an AgentEvent to AgentStep fields."""
    d = event.data
    kind = event.kind
    tool_name = d.get("name") if kind in ("tool_call", "tool_result") else None
    arguments = d.get("arguments") if kind == "tool_call" else None
    result = d.get("result") if kind == "tool_result" else (d if kind in ("final", "error") else None)
    content = d.get("content") or d.get("message") or (d.get("summary") if kind == "final" else None)
    return {
        "kind": kind,
        "tool_name": tool_name,
        "arguments": arguments,
        "result": result,
        "content": str(content) if content is not None else None,
    }


async def run_investigation(
    session: AsyncSession,
    repository_id: uuid.UUID,
    bug_report: str,
    llm: LLMClient,
    indexer: IndexerClient,
    embedder: EmbeddingClient,
    title: str | None = None,
    max_iterations: int = 12,
) -> AsyncIterator[AgentEvent]:
    """Create an investigation, run the agent, persist `agent_steps`, stream events."""
    repo = (await session.execute(select(Repository).where(Repository.id == repository_id))).scalar_one_or_none()
    if repo is None:
        raise RepositoryNotFoundError(str(repository_id))

    repo_path = repo.local_path or repo.source

    investigation = Investigation(repository_id=repository_id, bug_report=bug_report, title=title, status="running")
    session.add(investigation)
    await session.flush()

    executor = IndexerToolExecutor(indexer, repo_path, session=session, repository_id=repository_id, embedder=embedder)
    agent = Agent(llm, executor, max_iterations=max_iterations)

    step_index = 0
    try:
        async for event in agent.run(bug_report, repo_path, str(repository_id)):
            fields = _event_to_step(event)
            session.add(
                AgentStep(
                    investigation_id=investigation.id,
                    step_index=step_index,
                    kind=str(fields["kind"]),
                    tool_name=fields["tool_name"],
                    arguments=fields["arguments"],
                    result=fields["result"],
                    content=fields["content"],
                )
            )
            step_index += 1

            if event.kind == "final":
                investigation.status = "completed"
                investigation.root_cause = event.data.get("root_cause")
                investigation.suggested_patch = event.data.get("suggested_patch")
                investigation.summary = event.data.get("summary")
                investigation.completed_at = datetime.now(UTC)
            elif event.kind == "error":
                investigation.status = "failed"

            await session.flush()
            yield event
    except Exception as exc:  # noqa: BLE001
        investigation.status = "failed"
        session.add(AgentStep(investigation_id=investigation.id, step_index=step_index, kind="error", content=str(exc)))
        await session.flush()
        yield AgentEvent("error", {"message": str(exc)})

    await session.commit()
