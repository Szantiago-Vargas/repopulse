"""Semantic search logic (pgvector) tested with a mocked session + embedder."""

from __future__ import annotations

import uuid

from app.agent.embeddings import NoopEmbeddings
from app.agent.semantic import semantic_search
from app.models.code_chunk import CodeChunk


class _Result:
    def __init__(self, rows: list) -> None:
        self._rows = rows

    def all(self) -> list:
        return self._rows


class FakeSession:
    def __init__(self, rows: list) -> None:
        self.rows = rows

    async def execute(self, stmt) -> _Result:  # noqa: ANN001
        return _Result(self.rows)


def _chunk(file_path: str, content: str) -> CodeChunk:
    return CodeChunk(
        repository_id=uuid.uuid4(),
        file_path=file_path,
        kind="function",
        name="f",
        symbol="f",
        start_line=1,
        end_line=2,
        content=content,
    )


async def test_semantic_search_maps_rows_and_score() -> None:
    chunk = _chunk("a.py", "def f(): ...")
    session = FakeSession([(chunk, 0.1)])  # distance 0.1 -> similarity 0.9
    hits = await semantic_search(session, chunk.repository_id, "find f", NoopEmbeddings(dim=1536), top_k=3)  # type: ignore[arg-type]
    assert len(hits) == 1
    h = hits[0]
    assert h.file_path == "a.py"
    assert abs(h.score - 0.9) < 1e-6
    assert h.start_line == 1


async def test_semantic_search_empty_query() -> None:
    session = FakeSession([])
    hits = await semantic_search(session, uuid.uuid4(), "   ", NoopEmbeddings(dim=8), top_k=5)  # type: ignore[arg-type]
    assert hits == []


async def test_semantic_search_embeds_query() -> None:
    class RecordingEmbedder(NoopEmbeddings):
        def __init__(self) -> None:
            super().__init__(dim=4)
            self.queries: list[list[str]] = []

        async def embed(self, texts):  # noqa: ANN001,ANN201
            self.queries.append(texts)
            return await super().embed(texts)

    emb = RecordingEmbedder()
    await semantic_search(FakeSession([]), uuid.uuid4(), "find root cause", emb, top_k=5)  # type: ignore[arg-type]
    assert emb.queries == [["find root cause"]]
