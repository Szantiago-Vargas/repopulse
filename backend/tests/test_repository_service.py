"""TDD tests for the repository data-access layer (no HTTP)."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.repository import RepositoryCreate
from app.services.repository_service import RepositoryService


async def test_service_create_and_get(db_session: AsyncSession) -> None:
    svc = RepositoryService(db_session)
    created = await svc.create(RepositoryCreate(name="svc", source="https://example.com/svc.git"))
    assert created.id is not None
    fetched = await svc.get(created.id)
    assert fetched is not None
    assert fetched.name == "svc"


async def test_service_list(db_session: AsyncSession) -> None:
    svc = RepositoryService(db_session)
    await svc.create(RepositoryCreate(name="one", source="https://example.com/1.git"))
    await svc.create(RepositoryCreate(name="two", source="https://example.com/2.git"))
    items = await svc.list()
    assert len(items) >= 2


async def test_service_get_missing_returns_none(db_session: AsyncSession) -> None:
    import uuid

    svc = RepositoryService(db_session)
    assert await svc.get(uuid.uuid4()) is None
