"""Pydantic v2 schemas for repository registration."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SourceType = Literal["git_url", "local_path"]
RepoStatus = Literal["registered", "indexing", "indexed", "error"]


class RepositoryCreate(BaseModel):
    """Payload to register a repository."""

    name: str = Field(min_length=1, max_length=255)
    source: str = Field(min_length=1, max_length=2048, description="Git repository URL or local path")
    source_type: SourceType = "git_url"
    description: str | None = Field(default=None, max_length=2048)
    default_branch: str | None = Field(default=None, max_length=255)


class RepositoryUpdate(BaseModel):
    """Partial update payload."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2048)
    default_branch: str | None = Field(default=None, max_length=255)
    status: RepoStatus | None = None


class RepositoryRead(BaseModel):
    """Repository as returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    source: str
    source_type: SourceType
    description: str | None = None
    default_branch: str | None = None
    local_path: str | None = None
    status: RepoStatus = "registered"
    created_at: datetime
    updated_at: datetime
