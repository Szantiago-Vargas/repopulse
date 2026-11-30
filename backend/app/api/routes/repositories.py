"""Repository registration endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.repository import RepositoryCreate, RepositoryRead, RepositoryUpdate
from app.services.repository_service import RepositoryService

router = APIRouter(prefix="/repositories", tags=["repositories"])


def _service(session: AsyncSession = Depends(get_db)) -> RepositoryService:
    return RepositoryService(session)


@router.post("", response_model=RepositoryRead, status_code=status.HTTP_201_CREATED)
async def register_repository(payload: RepositoryCreate, svc: RepositoryService = Depends(_service)) -> RepositoryRead:
    """Register a repository (Git URL or local path)."""
    repo = await svc.create(payload)
    return RepositoryRead.model_validate(repo)


@router.get("", response_model=list[RepositoryRead])
async def list_repositories(svc: RepositoryService = Depends(_service)) -> list[RepositoryRead]:
    """List all registered repositories."""
    repos = await svc.list()
    return [RepositoryRead.model_validate(r) for r in repos]


@router.get("/{repo_id}", response_model=RepositoryRead)
async def get_repository(repo_id: uuid.UUID, svc: RepositoryService = Depends(_service)) -> RepositoryRead:
    """Fetch a repository by id."""
    repo = await svc.get(repo_id)
    if repo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="repository not found")
    return RepositoryRead.model_validate(repo)


@router.patch("/{repo_id}", response_model=RepositoryRead)
async def update_repository(
    repo_id: uuid.UUID, payload: RepositoryUpdate, svc: RepositoryService = Depends(_service)
) -> RepositoryRead:
    """Update a repository."""
    repo = await svc.update(repo_id, payload)
    if repo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="repository not found")
    return RepositoryRead.model_validate(repo)


@router.delete("/{repo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_repository(repo_id: uuid.UUID, svc: RepositoryService = Depends(_service)) -> None:
    """Delete a repository."""
    ok = await svc.delete(repo_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="repository not found")
