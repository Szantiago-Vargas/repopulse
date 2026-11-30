"""Async gRPC client for the Rust `indexer.v1.Indexer` service + domain types."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

import grpc

from app.indexer.pb import indexer_pb2, indexer_pb2_grpc

# Generated protobuf module has no type stubs; treat dynamically.
pb2: Any = indexer_pb2

# ---------------------------------------------------------------------------
# Domain types (decoupled from protobuf)
# ---------------------------------------------------------------------------


@dataclass
class IndexedChunk:
    file_path: str
    language: str
    kind: str
    name: str
    symbol: str
    start_line: int
    end_line: int
    content: str


@dataclass
class FileInfo:
    path: str
    size_bytes: int
    is_binary: bool
    language: str


@dataclass
class SearchHit:
    file_path: str
    line: int
    column: int
    line_text: str
    symbol: str
    kind: str


@dataclass
class IndexResult:
    repo_id: str
    root_path: str
    files_scanned: int
    files_indexed: int
    chunks_extracted: int
    chunks: list[IndexedChunk] = field(default_factory=list)
    truncated: bool = False


@dataclass
class ReadResult:
    file_path: str
    content: str
    total_lines: int
    start_line: int
    end_line: int
    truncated: bool
    language: str


# ---------------------------------------------------------------------------
# Client protocol (mockable) + gRPC implementation
# ---------------------------------------------------------------------------


@runtime_checkable
class IndexerClient(Protocol):
    """Abstraction over the Rust indexer service."""

    async def index_repo(
        self,
        repo_path: str,
        repo_id: str = "",
        respect_gitignore: bool = True,
        max_chunks: int = 0,
    ) -> IndexResult: ...

    async def list_files(
        self,
        repo_path: str,
        path_filter: str = "",
        max_results: int = 0,
        respect_gitignore: bool = True,
    ) -> list[FileInfo]: ...

    async def search_code(
        self,
        repo_path: str,
        query: str,
        mode: str = "substring",
        case_sensitive: bool = True,
        max_results: int = 0,
        language: str = "",
        path_filter: str = "",
    ) -> list[SearchHit]: ...

    async def read_file(
        self,
        repo_path: str,
        file_path: str,
        start_line: int = 0,
        end_line: int = 0,
        max_bytes: int = 0,
    ) -> ReadResult: ...


def _norm_addr(addr: str) -> str:
    """grpc wants host:port, not a URL."""
    a = addr.strip()
    for prefix in ("http://", "https://"):
        if a.startswith(prefix):
            a = a[len(prefix) :]
    return a.rstrip("/")


def _mode_to_pb(mode: str) -> int:
    m = (mode or "substring").lower()
    table = {
        "substring": pb2.SEARCH_MODE_SUBSTRING,
        "regex": pb2.SEARCH_MODE_REGEX,
        "symbol": pb2.SEARCH_MODE_SYMBOL,
    }
    return int(table.get(m) or pb2.SEARCH_MODE_SUBSTRING)


class GrpcIndexerClient:
    """Concrete async gRPC client."""

    def __init__(self, addr: str = "localhost:50051") -> None:
        self._addr = _norm_addr(addr)
        self._channel = grpc.aio.insecure_channel(self._addr)
        self._stub = indexer_pb2_grpc.IndexerStub(self._channel)

    async def close(self) -> None:
        await self._channel.close()

    async def index_repo(
        self,
        repo_path: str,
        repo_id: str = "",
        respect_gitignore: bool = True,
        max_chunks: int = 0,
    ) -> IndexResult:
        resp = await self._stub.IndexRepo(
            pb2.IndexRepoRequest(
                repo_path=repo_path,
                repo_id=repo_id,
                respect_gitignore=respect_gitignore,
                max_chunks=max_chunks,
            )
        )
        chunks = [
            IndexedChunk(
                file_path=c.file_path,
                language=c.language,
                kind=c.kind,
                name=c.name,
                symbol=c.symbol,
                start_line=c.start_line,
                end_line=c.end_line,
                content=c.content,
            )
            for c in resp.chunks
        ]
        return IndexResult(
            repo_id=resp.repo_id,
            root_path=resp.root_path,
            files_scanned=resp.files_scanned,
            files_indexed=resp.files_indexed,
            chunks_extracted=resp.chunks_extracted,
            chunks=chunks,
            truncated=resp.truncated,
        )

    async def list_files(
        self,
        repo_path: str,
        path_filter: str = "",
        max_results: int = 0,
        respect_gitignore: bool = True,
    ) -> list[FileInfo]:
        resp = await self._stub.ListFiles(
            pb2.ListFilesRequest(
                repo_path=repo_path,
                path_filter=path_filter,
                max_results=max_results,
                respect_gitignore=respect_gitignore,
            )
        )
        return [
            FileInfo(path=f.path, size_bytes=f.size_bytes, is_binary=f.is_binary, language=f.language)
            for f in resp.files
        ]

    async def search_code(
        self,
        repo_path: str,
        query: str,
        mode: str = "substring",
        case_sensitive: bool = True,
        max_results: int = 0,
        language: str = "",
        path_filter: str = "",
    ) -> list[SearchHit]:
        resp = await self._stub.SearchCode(
            pb2.SearchCodeRequest(
                repo_path=repo_path,
                query=query,
                mode=_mode_to_pb(mode),
                case_sensitive=case_sensitive,
                max_results=max_results,
                language=language,
                path_filter=path_filter,
            )
        )
        return [
            SearchHit(
                file_path=m.file_path, line=m.line, column=m.column, line_text=m.line_text, symbol=m.symbol, kind=m.kind
            )
            for m in resp.matches
        ]

    async def read_file(
        self,
        repo_path: str,
        file_path: str,
        start_line: int = 0,
        end_line: int = 0,
        max_bytes: int = 0,
    ) -> ReadResult:
        resp = await self._stub.ReadFile(
            pb2.ReadFileRequest(
                repo_path=repo_path,
                file_path=file_path,
                start_line=start_line,
                end_line=end_line,
                max_bytes=max_bytes,
            )
        )
        return ReadResult(
            file_path=resp.file_path,
            content=resp.content,
            total_lines=resp.total_lines,
            start_line=resp.start_line,
            end_line=resp.end_line,
            truncated=resp.truncated,
            language=resp.language,
        )
