"""Phase 4 API tests: indexing endpoint + SSE investigation streaming (mocked deps)."""

from __future__ import annotations

import json
import uuid

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.llm import LLMResponse
from app.api.routes.indexing import get_embedder, get_indexer
from app.api.routes.investigations import get_llm
from app.indexer.client import IndexedChunk
from app.main import app
from app.models.repository import Repository


class FakeIndexer:
    async def index_repo(self, repo_path, repo_id="", respect_gitignore=True, max_chunks=0):  # noqa: ANN001,ANN201
        from app.indexer.client import IndexResult

        return IndexResult(
            repo_id=repo_id,
            root_path=repo_path,
            files_scanned=1,
            files_indexed=1,
            chunks_extracted=1,
            chunks=[
                IndexedChunk(
                    file_path="a.rs",
                    language="rust",
                    kind="block",
                    name="",
                    symbol="",
                    start_line=1,
                    end_line=1,
                    content="x",
                )
            ],
        )

    async def list_files(self, *a, **k):  # noqa: ANN001,ANN201,ANN202
        return []

    async def search_code(self, *a, **k):  # noqa: ANN001,ANN201,ANN202
        return []

    async def read_file(self, repo_path, file_path, start_line=0, end_line=0, max_bytes=0):  # noqa: ANN001,ANN201
        from app.indexer.client import ReadResult

        return ReadResult(
            file_path=file_path, content="x", total_lines=1, start_line=1, end_line=1, truncated=False, language=""
        )


class FakeEmbedder:
    async def embed(self, texts):  # noqa: ANN001,ANN201
        return [[0.0] * 8 for _ in texts]


class FakeLLM:
    async def chat_with_tools(self, messages, tools, model=None):  # noqa: ANN001,ANN201
        return LLMResponse(content='{"root_cause": "rc", "suggested_patch": "p", "summary": "s"}')


def _override_deps() -> None:
    app.dependency_overrides[get_indexer] = lambda: FakeIndexer()
    app.dependency_overrides[get_embedder] = lambda: FakeEmbedder()
    app.dependency_overrides[get_llm] = lambda: FakeLLM()


async def _register(client: httpx.AsyncClient, db_session: AsyncSession) -> uuid.UUID:
    repo = Repository(name="r", source="/srv/repo", source_type="local_path")
    db_session.add(repo)
    await db_session.flush()
    return repo.id


async def test_index_endpoint(client: httpx.AsyncClient, db_session: AsyncSession) -> None:
    _override_deps()
    repo_id = await _register(client, db_session)
    resp = await client.post(f"/repositories/{repo_id}/index")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["chunks_indexed"] == 1
    assert body["repository_id"] == str(repo_id)
    app.dependency_overrides.clear()


async def test_index_endpoint_404_unknown_repo(client: httpx.AsyncClient) -> None:
    _override_deps()
    resp = await client.post(f"/repositories/{uuid.uuid4()}/index")
    assert resp.status_code == 404
    app.dependency_overrides.clear()


async def test_investigation_sse_stream(client: httpx.AsyncClient, db_session: AsyncSession) -> None:
    _override_deps()
    repo_id = await _register(client, db_session)

    resp = await client.post("/investigations", json={"repository_id": str(repo_id), "bug_report": "it crashes"})
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"].startswith("text/event-stream")

    body = resp.text
    # SSE events
    assert "event: start" in body
    assert "event: final" in body

    # parse a data line
    data_lines = [ln[len("data: ") :] for ln in body.splitlines() if ln.startswith("data: ")]
    assert data_lines
    payloads = [json.loads(d) for d in data_lines]
    final = [p for p in payloads if "root_cause" in p][-1]
    assert final["root_cause"] == "rc"
    app.dependency_overrides.clear()
