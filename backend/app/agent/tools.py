"""Agent tool schemas + executor backed by the Rust indexer + pgvector."""

from __future__ import annotations

import uuid
from typing import Any, Protocol, runtime_checkable

from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.embeddings import EmbeddingClient
from app.agent.semantic import semantic_search
from app.indexer.client import IndexerClient

# OpenAI-style function/tool schemas.
TOOL_NAMES = ["list_files", "search_code", "semantic_search", "read_file"]

TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List files in the repository (honors .gitignore).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path_filter": {"type": "string", "description": "Optional repo-relative prefix filter."},
                    "max_results": {"type": "integer", "description": "Max files to return."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_code",
            "description": "Structural / regex / symbol search over repository code.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query."},
                    "mode": {"type": "string", "enum": ["substring", "regex", "symbol"], "default": "substring"},
                    "case_sensitive": {"type": "boolean", "default": True},
                    "max_results": {"type": "integer"},
                    "language": {"type": "string"},
                    "path_filter": {"type": "string"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "semantic_search",
            "description": "Semantic (embedding) search over indexed code chunks.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "top_k": {"type": "integer", "default": 5},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a file (or line range) with line numbers.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {"type": "string", "description": "Repo-relative file path."},
                    "start_line": {"type": "integer", "default": 0},
                    "end_line": {"type": "integer", "default": 0},
                    "max_bytes": {"type": "integer", "default": 0},
                },
                "required": ["file_path"],
            },
        },
    },
]


@runtime_checkable
class ToolExecutor(Protocol):
    """Executes a named tool with JSON arguments, returning a JSON-able result."""

    async def execute(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]: ...


class IndexerToolExecutor:
    """ToolExecutor backed by the Rust `IndexerClient` + pgvector semantic search."""

    def __init__(
        self,
        indexer: IndexerClient,
        repo_path: str,
        session: AsyncSession | None = None,
        repository_id: uuid.UUID | None = None,
        embedder: EmbeddingClient | None = None,
        top_k: int = 5,
    ) -> None:
        self.indexer = indexer
        self.repo_path = repo_path
        self.session = session
        self.repository_id = repository_id
        self.embedder = embedder
        self.top_k = top_k

    async def execute(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        try:
            if name == "list_files":
                files = await self.indexer.list_files(
                    self.repo_path,
                    path_filter=str(arguments.get("path_filter", "")),
                    max_results=int(arguments.get("max_results", 0) or 0),
                )
                return {"files": [f.__dict__ for f in files]}

            if name == "search_code":
                hits = await self.indexer.search_code(
                    self.repo_path,
                    query=str(arguments.get("query", "")),
                    mode=str(arguments.get("mode", "substring")),
                    case_sensitive=bool(arguments.get("case_sensitive", True)),
                    max_results=int(arguments.get("max_results", 0) or 0),
                    language=str(arguments.get("language", "")),
                    path_filter=str(arguments.get("path_filter", "")),
                )
                return {"matches": [h.__dict__ for h in hits], "count": len(hits)}

            if name == "semantic_search":
                if self.session is None or self.repository_id is None or self.embedder is None:
                    return {"error": "semantic_search is unavailable (no database/embeddings)", "matches": []}
                sem_hits = await semantic_search(
                    self.session,
                    self.repository_id,
                    str(arguments.get("query", "")),
                    self.embedder,
                    top_k=int(arguments.get("top_k", self.top_k) or self.top_k),
                )
                return {"matches": [h.__dict__ for h in sem_hits], "count": len(sem_hits)}

            if name == "read_file":
                result = await self.indexer.read_file(
                    self.repo_path,
                    file_path=str(arguments.get("file_path", "")),
                    start_line=int(arguments.get("start_line", 0) or 0),
                    end_line=int(arguments.get("end_line", 0) or 0),
                    max_bytes=int(arguments.get("max_bytes", 0) or 0),
                )
                return result.__dict__

            return {"error": f"unknown tool: {name}"}
        except Exception as exc:  # noqa: BLE001 - tool errors are returned to the model
            return {"error": str(exc)}
