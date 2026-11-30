"""Repository data-access service (async SQLAlchemy)."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.repository import Repository
from app.schemas.repository import RepositoryCreate, RepositoryUpdate


class RepositoryService:
    """CRUD for repositories, transactional per call."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, data: RepositoryCreate) -> Repository:
        repo = Repository(
            name=data.name,
            source=data.source,
            source_type=data.source_type,
            description=data.description,
            default_branch=data.default_branch,
            status="registered",
        )
        self.session.add(repo)
        await self.session.commit()
        await self.session.refresh(repo)
        return repo

    async def get(self, repo_id: uuid.UUID) -> Repository | None:
        return await self.session.get(Repository, repo_id)

    async def list(self) -> list[Repository]:
        result = await self.session.execute(select(Repository).order_by(Repository.created_at))
        return list(result.scalars().all())

    async def update(self, repo_id: uuid.UUID, data: RepositoryUpdate) -> Repository | None:
        repo = await self.get(repo_id)
        if repo is None:
            return None
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(repo, field, value)
        await self.session.commit()
        await self.session.refresh(repo)
        return repo

    async def delete(self, repo_id: uuid.UUID) -> bool:
        repo = await self.get(repo_id)
        if repo is None:
            return False
        await self.session.delete(repo)
        await self.session.commit()
        return True
