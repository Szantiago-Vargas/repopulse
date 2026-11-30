"""Indexing pipeline tests with mocked gRPC indexer + mocked embeddings."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.indexer.client import IndexedChunk, IndexResult
from app.models.code_chunk import CodeChunk
from app.models.repository import Repository
from app.services.indexing_service import RepositoryNotFoundError, index_repository

RID = uuid.uuid4()


class FakeIndexer:
    def __init__(self, chunks: list[IndexedChunk]) -> None:
        self.chunks = chunks
        self.calls: list[str] = []

    async def index_repo(self, repo_path, repo_id="", respect_gitignore=True, max_chunks=0):  # noqa: ANN001,ANN201
        self.calls.append(repo_path)
        return IndexResult(
            repo_id=repo_id,
            root_path=repo_path,
            files_scanned=2,
            files_indexed=1,
            chunks_extracted=len(self.chunks),
            chunks=self.chunks,
        )

    async def list_files(self, *a, **k): ...  # noqa: ANN001,ANN201,ANN202
    async def search_code(self, *a, **k): ...  # noqa: ANN001,ANN201,ANN202
    async def read_file(self, *a, **k): ...  # noqa: ANN001,ANN201,ANN202


class FakeEmbedder:
    def __init__(self, dim: int = 8) -> None:
        self.dim = dim
        self.batches: list[list[str]] = []

    async def embed(self, texts):  # noqa: ANN001,ANN201
        self.batches.append(list(texts))
        return [[0.1] * self.dim for _ in texts]


def _chunks() -> list[IndexedChunk]:
    return [
        IndexedChunk(
            file_path="a.rs",
            language="rust",
            kind="function",
            name="f",
            symbol="f",
            start_line=1,
            end_line=3,
            content="fn f() {}",
        ),
        IndexedChunk(
            file_path="b.py",
            language="python",
            kind="function",
            name="g",
            symbol="g",
            start_line=5,
            end_line=9,
            content="def g(): ...",
        ),
    ]


async def test_index_repository_stores_chunks_with_embeddings(db_session: AsyncSession) -> None:
    repo = Repository(name="r", source="/srv/repo", source_type="local_path", status="registered")
    db_session.add(repo)
    await db_session.flush()

    indexer = FakeIndexer(_chunks())
    embedder = FakeEmbedder(dim=8)

    stats = await index_repository(db_session, repo.id, indexer, embedder)

    assert stats.files_scanned == 2
    assert stats.files_indexed == 1
    assert stats.chunks_indexed == 2
    assert stats.embeddings_generated == 2
    assert indexer.calls == ["/srv/repo"]
    # embeddings requested for chunk contents
    assert embedder.batches and embedder.batches[0] == ["fn f() {}", "def g(): ..."]

    count = (await db_session.execute(select(func.count()).select_from(CodeChunk))).scalar_one()
    assert count == 2

    rows = (await db_session.execute(select(CodeChunk).order_by(CodeChunk.file_path))).scalars().all()
    assert {r.file_path for r in rows} == {"a.rs", "b.py"}
    assert rows[0].embedding is not None
    assert rows[0].start_line == 1 and rows[0].end_line == 3
    assert rows[0].kind == "function"

    # repository marked indexed
    await db_session.refresh(repo)
    assert repo.status == "indexed"


async def test_index_repository_missing_repo_raises(db_session: AsyncSession) -> None:
    try:
        await index_repository(db_session, uuid.uuid4(), FakeIndexer([]), FakeEmbedder())
    except RepositoryNotFoundError:
        return
    raise AssertionError("expected RepositoryNotFoundError")


async def test_index_repository_replaces_existing_chunks(db_session: AsyncSession) -> None:
    repo = Repository(name="r", source="/srv/repo", source_type="local_path")
    db_session.add(repo)
    await db_session.flush()

    await index_repository(db_session, repo.id, FakeIndexer(_chunks()), FakeEmbedder(dim=8))
    # re-index with a single chunk; old ones replaced
    await index_repository(db_session, repo.id, FakeIndexer(_chunks()[:1]), FakeEmbedder(dim=8))

    count = (await db_session.execute(select(func.count()).select_from(CodeChunk))).scalar_one()
    assert count == 1
