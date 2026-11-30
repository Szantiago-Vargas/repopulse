"""TDD tests for SQLAlchemy models & schema."""

from __future__ import annotations

import app.models  # noqa: F401
from app.core.database import Base

EXPECTED_TABLES = {"repositories", "code_chunks", "investigations", "agent_steps", "eval_runs"}


def test_all_five_tables_defined() -> None:
    tables = set(Base.metadata.tables.keys())
    assert tables >= EXPECTED_TABLES


def test_code_chunks_has_vector_embedding_column() -> None:
    table = Base.metadata.tables["code_chunks"]
    assert "embedding" in table.columns
    # on PostgreSQL the column type is `vector`
    col_type = str(table.columns["embedding"].type).lower()
    assert "vector" in col_type


def test_code_chunks_line_columns() -> None:
    cols = Base.metadata.tables["code_chunks"].columns
    assert "start_line" in cols and "end_line" in cols
    assert "file_path" in cols and "language" in cols and "content" in cols


def test_code_chunks_references_repositories() -> None:
    table = Base.metadata.tables["code_chunks"]
    fks = {fk.column.table.name for fk in table.foreign_keys}
    assert "repositories" in fks


def test_repositories_fields() -> None:
    cols = set(Base.metadata.tables["repositories"].columns.keys())
    assert {"id", "name", "source", "source_type", "status", "created_at", "updated_at"} <= cols


def test_agent_steps_trace_fields() -> None:
    cols = set(Base.metadata.tables["agent_steps"].columns.keys())
    assert {"investigation_id", "step_index", "kind", "tool_name", "arguments", "result"} <= cols
    fks = {fk.column.table.name for fk in Base.metadata.tables["agent_steps"].foreign_keys}
    assert "investigations" in fks


def test_eval_runs_metrics_fields() -> None:
    cols = set(Base.metadata.tables["eval_runs"].columns.keys())
    assert {"total", "passed", "failed", "pass_rate", "metrics", "results"} <= cols
