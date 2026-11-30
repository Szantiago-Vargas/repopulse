"""Investigation service: persist investigation + agent_steps, stream events."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.llm import LLMResponse, ToolCall
from app.models.agent_step import AgentStep
from app.models.investigation import Investigation
from app.models.repository import Repository
from app.services.investigation_service import run_investigation


class FakeLLM:
    def __init__(self) -> None:
        self.n = 0

    async def chat_with_tools(self, messages, tools, model=None):  # noqa: ANN001,ANN201
        self.n += 1
        if self.n == 1:
            return LLMResponse(tool_calls=[ToolCall(id="1", name="read_file", arguments={"file_path": "a.rs"})])
        return LLMResponse(content='{"root_cause": "bug", "suggested_patch": "fix", "summary": "done"}')


class FakeIndexer:
    async def index_repo(self, *a, **k): ...  # noqa: ANN001,ANN201,ANN202

    async def list_files(self, *a, **k):  # noqa: ANN001,ANN201,ANN202
        return []

    async def search_code(self, *a, **k):  # noqa: ANN001,ANN201,ANN202
        return []

    async def read_file(self, repo_path, file_path, start_line=0, end_line=0, max_bytes=0):  # noqa: ANN001,ANN201
        from app.indexer.client import ReadResult

        return ReadResult(
            file_path=file_path, content="x", total_lines=1, start_line=1, end_line=1, truncated=False, language="rust"
        )


class FakeEmbedder:
    async def embed(self, texts):  # noqa: ANN001,ANN201
        return [[0.0] * 8 for _ in texts]


async def test_run_investigation_persists_trace(db_session: AsyncSession) -> None:
    repo = Repository(name="r", source="/srv/repo", source_type="local_path")
    db_session.add(repo)
    await db_session.flush()

    events = [
        e
        async for e in run_investigation(
            db_session, repo.id, "it crashes", FakeLLM(), FakeIndexer(), FakeEmbedder(), title="crash"
        )
    ]
    kinds = [e.kind for e in events]
    assert kinds[0] == "start"
    assert "tool_call" in kinds and "tool_result" in kinds
    assert kinds[-1] == "final"

    # investigation persisted + completed
    invs = (await db_session.execute(select(Investigation))).scalars().all()
    assert len(invs) == 1
    inv = invs[0]
    assert inv.bug_report == "it crashes"
    assert inv.title == "crash"
    assert inv.status == "completed"
    assert inv.root_cause == "bug"
    assert inv.suggested_patch == "fix"
    assert inv.completed_at is not None

    # agent steps persisted in order
    steps = (await db_session.execute(select(AgentStep).order_by(AgentStep.step_index))).scalars().all()
    assert len(steps) == len(events)
    assert [s.step_index for s in steps] == list(range(len(steps)))
    assert any(s.kind == "tool_call" and s.tool_name == "read_file" for s in steps)
    assert any(s.kind == "tool_result" and s.tool_name == "read_file" for s in steps)
    assert steps[-1].kind == "final"
