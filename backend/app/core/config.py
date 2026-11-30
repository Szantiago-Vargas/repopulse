"""Application configuration (pydantic-settings, reads environment / .env)."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """RepoPulse settings."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False)

    # App
    app_name: str = "RepoPulse"
    app_version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "info"

    # Database (async driver: asyncpg for PostgreSQL + pgvector; aiosqlite for tests)
    database_url: str = "postgresql+asyncpg://repopulse:repopulse@localhost:5432/repopulse"

    # LLM provider (OpenAI-compatible; OpenAI or local Ollama)
    openai_base_url: str = "https://api.openai.com/v1"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"

    # Embedding dimension for the pgvector `code_chunks.embedding` column
    embedding_dim: int = 1536

    # Rust indexer gRPC
    indexer_grpc_addr: str = "http://localhost:50051"

    # CORS
    cors_origins: str = "http://localhost:5173"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
