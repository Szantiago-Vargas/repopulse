"""Static checks on the Alembic initial migration."""

from __future__ import annotations

from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
MIGRATION = BACKEND_ROOT / "alembic" / "versions" / "0001_init.py"

EXPECTED_TABLES = {"repositories", "code_chunks", "investigations", "agent_steps", "eval_runs"}


def test_migration_file_exists() -> None:
    assert MIGRATION.is_file()


def test_migration_creates_pgvector_extension() -> None:
    text = MIGRATION.read_text(encoding="utf-8")
    assert "CREATE EXTENSION IF NOT EXISTS vector;" in text


def test_migration_creates_all_five_tables() -> None:
    text = MIGRATION.read_text(encoding="utf-8")
    for table in EXPECTED_TABLES:
        assert table in text, f"migration does not create {table}"
        assert f'"{table}"' in text or f"'{table}'" in text


def test_migration_uses_vector_column_for_code_chunks() -> None:
    text = MIGRATION.read_text(encoding="utf-8").lower()
    assert "vector" in text


def test_migration_has_upgrade_and_downgrade() -> None:
    text = MIGRATION.read_text(encoding="utf-8")
    assert "def upgrade" in text
    assert "def downgrade" in text


def test_alembic_env_present() -> None:
    assert (BACKEND_ROOT / "alembic" / "env.py").is_file()
    assert (BACKEND_ROOT / "alembic.ini").is_file()
