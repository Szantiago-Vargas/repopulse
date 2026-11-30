"""Agent tool schemas + executor (mocked gRPC indexer)."""

from __future__ import annotations

import uuid

from app.agent.tools import TOOL_NAMES, TOOL_SCHEMAS, IndexerToolExecutor
from app.indexer.client import FileInfo, IndexedChunk, IndexResult, ReadResult, SearchHit

REPO = "/srv/repo"
RID = uuid.uuid4()


class FakeIndexer:
    """Mocked Rust gRPC indexer."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    async def index_repo(self, repo_path, repo_id="", respect_gitignore=True, max_chunks=0):  # noqa: ANN001,ANN201
        self.calls.append(("index_repo", {"repo_path": repo_path}))
        return IndexResult(
            repo_id=repo_id, root_path=repo_path, files_scanned=1, files_indexed=1, chunks_extracted=1, chunks=[]
        )

    async def list_files(self, repo_path, path_filter="", max_results=0, respect_gitignore=True):  # noqa: ANN001,ANN201
        self.calls.append(("list_files", {"repo_path": repo_path, "path_filter": path_filter}))
        return [FileInfo(path="src/main.rs", size_bytes=10, is_binary=False, language="rust")]

    async def search_code(
        self, repo_path, query, mode="substring", case_sensitive=True, max_results=0, language="", path_filter=""
    ):  # noqa: ANN001,ANN201
        self.calls.append(("search_code", {"repo_path": repo_path, "query": query, "mode": mode}))
        return [SearchHit(file_path="src/lib.rs", line=1, column=1, line_text="fn x()", symbol="x", kind="function")]

    async def read_file(self, repo_path, file_path, start_line=0, end_line=0, max_bytes=0):  # noqa: ANN001,ANN201
        self.calls.append(("read_file", {"repo_path": repo_path, "file_path": file_path}))
        return ReadResult(
            file_path=file_path,
            content="line1",
            total_lines=1,
            start_line=1,
            end_line=1,
            truncated=False,
            language="rust",
        )


def test_tool_names_and_schemas() -> None:
    assert TOOL_NAMES == ["list_files", "search_code", "semantic_search", "read_file"]
    assert {t["function"]["name"] for t in TOOL_SCHEMAS} == set(TOOL_NAMES)
    for t in TOOL_SCHEMAS:
        assert t["type"] == "function"
        assert "description" in t["function"]
        assert "parameters" in t["function"]


async def test_list_files_tool() -> None:
    idx = FakeIndexer()
    ex = IndexerToolExecutor(idx, REPO)
    out = await ex.execute("list_files", {"path_filter": "src"})
    assert out["files"][0]["path"] == "src/main.rs"
    assert idx.calls[-1][0] == "list_files"


async def test_search_code_tool() -> None:
    idx = FakeIndexer()
    ex = IndexerToolExecutor(idx, REPO)
    out = await ex.execute("search_code", {"query": "fn", "mode": "symbol"})
    assert out["count"] == 1
    assert out["matches"][0]["file_path"] == "src/lib.rs"
    assert idx.calls[-1][1]["mode"] == "symbol"


async def test_read_file_tool() -> None:
    idx = FakeIndexer()
    ex = IndexerToolExecutor(idx, REPO)
    out = await ex.execute("read_file", {"file_path": "src/main.rs", "start_line": 1})
    assert out["content"] == "line1"
    assert out["file_path"] == "src/main.rs"


async def test_unknown_tool_returns_error() -> None:
    ex = IndexerToolExecutor(FakeIndexer(), REPO)
    out = await ex.execute("nope", {})
    assert "error" in out


async def test_tool_error_is_returned_to_model() -> None:
    class Boom(FakeIndexer):
        async def read_file(self, *a, **k):  # noqa: ANN001,ANN201,ANN202
            raise RuntimeError("boom")

    ex = IndexerToolExecutor(Boom(), REPO)
    out = await ex.execute("read_file", {"file_path": "x"})
    assert out["error"] == "boom"


async def test_semantic_search_unavailable_without_db() -> None:
    ex = IndexerToolExecutor(FakeIndexer(), REPO, session=None, repository_id=None, embedder=None)
    out = await ex.execute("semantic_search", {"query": "x"})
    assert out["matches"] == []
    assert "error" in out


async def test_indexed_chunk_dataclass_defaults() -> None:
    c = IndexedChunk(
        file_path="a", language="rust", kind="function", name="x", symbol="x", start_line=1, end_line=2, content="..."
    )
    assert c.start_line == 1
