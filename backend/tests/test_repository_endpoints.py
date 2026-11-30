"""TDD tests for repository registration endpoints."""

from __future__ import annotations

import httpx


async def test_register_repository_created(client: httpx.AsyncClient) -> None:
    payload = {
        "name": "my-project",
        "source": "https://github.com/example/my-project.git",
        "source_type": "git_url",
        "default_branch": "main",
        "description": "Example repo",
    }
    resp = await client.post("/repositories", json=payload)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["id"]
    assert body["name"] == "my-project"
    assert body["source"] == "https://github.com/example/my-project.git"
    assert body["source_type"] == "git_url"
    assert body["status"] == "registered"
    assert body["default_branch"] == "main"
    assert body["created_at"]


async def test_register_local_path_repository(client: httpx.AsyncClient) -> None:
    resp = await client.post(
        "/repositories", json={"name": "local", "source": "/srv/code/app", "source_type": "local_path"}
    )
    assert resp.status_code == 201
    assert resp.json()["source_type"] == "local_path"


async def test_register_defaults_source_type_git_url(client: httpx.AsyncClient) -> None:
    resp = await client.post("/repositories", json={"name": "x", "source": "https://example.com/r.git"})
    assert resp.status_code == 201
    assert resp.json()["source_type"] == "git_url"


async def test_list_repositories(client: httpx.AsyncClient) -> None:
    await client.post("/repositories", json={"name": "a", "source": "https://example.com/a.git"})
    await client.post("/repositories", json={"name": "b", "source": "https://example.com/b.git"})
    resp = await client.get("/repositories")
    assert resp.status_code == 200
    names = {r["name"] for r in resp.json()}
    assert {"a", "b"} <= names


async def test_get_repository_by_id(client: httpx.AsyncClient) -> None:
    created = (await client.post("/repositories", json={"name": "solo", "source": "https://example.com/s.git"})).json()
    resp = await client.get(f"/repositories/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["id"] == created["id"]
    assert resp.json()["name"] == "solo"


async def test_get_missing_repository_404(client: httpx.AsyncClient) -> None:
    resp = await client.get("/repositories/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404


async def test_register_validation_error_422(client: httpx.AsyncClient) -> None:
    # missing required `source`
    resp = await client.post("/repositories", json={"name": "nope"})
    assert resp.status_code == 422
    # empty name
    resp2 = await client.post("/repositories", json={"name": "", "source": "https://example.com/x.git"})
    assert resp2.status_code == 422
