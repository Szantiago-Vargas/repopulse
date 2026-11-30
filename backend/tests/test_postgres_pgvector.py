"""Integration test against a real PostgreSQL + pgvector database.

Skipped unless TEST_DATABASE_URL is set, e.g.:
  TEST_DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/db pytest -m postgres
"""

from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.models  # noqa: F401
from app.core.database import Base

pytestmark = pytest.mark.postgres


@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL not set; PostgreSQL unavailable")
async def test_pgvector_extension_and_vector_column() -> None:
    url = os.environ["TEST_DATABASE_URL"]
    engine = create_async_engine(url)
    try:
        async with engine.begin() as conn:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
            await conn.run_sync(Base.metadata.create_all)

        session_maker = async_sessionmaker(engine, expire_on_commit=False)
        async with session_maker() as session:
            repo_id = uuid.uuid4()
            await session.execute(
                text(
                    "INSERT INTO repositories (id, name, source, source_type, status) "
                    "VALUES (:id, 't', 'x', 'local_path', 'registered')"
                ),
                {"id": str(repo_id)},
            )
            # embedding dimension from the model; use a zero vector
            dim = Base.metadata.tables["code_chunks"].columns["embedding"].type.dim  # type: ignore[attr-defined]
            vec = "[" + ",".join("0" for _ in range(dim)) + "]"
            await session.execute(
                text(
                    "INSERT INTO code_chunks "
                    "(id, repository_id, file_path, kind, start_line, end_line, content, embedding) "
                    "VALUES (:id, :repo, 'f.py', 'block', 1, 1, 'x', :vec)"
                ),
                {"id": str(uuid.uuid4()), "repo": str(repo_id), "vec": vec},
            )
            await session.commit()

            result = await session.execute(text("SELECT embedding IS NOT NULL FROM code_chunks LIMIT 1"))
            assert result.scalar() is True
    finally:
        await engine.dispose()
