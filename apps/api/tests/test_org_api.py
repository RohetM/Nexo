"""
Phase 7 Tests: Organization REST API
"""
import pytest
import pytest_asyncio
from pathlib import Path
from httpx import AsyncClient


@pytest_asyncio.fixture
async def media_root_setup(db_session, tmp_path):
    from app.models.media import MediaRoot
    td = tmp_path / "media_api"
    td.mkdir()
    root = MediaRoot(name="API Test Root", path=str(td), is_active=True)
    db_session.add(root)
    await db_session.commit()
    await db_session.refresh(root)
    return root, td


@pytest_asyncio.fixture
async def org_root(tmp_path):
    org = tmp_path / "ApiOrganized"
    org.mkdir()
    return org


# ---- Template Preview ----

@pytest.mark.asyncio
async def test_template_preview_default(client: AsyncClient):
    resp = await client.post(
        "/api/organization/templates/preview",
        json={
            "movie_template": "Movies/{title} ({year})/{title} ({year}){ext}",
            "tv_template": "TV Shows/{show}/Season {season:02d}/{show} - S{season:02d}E{episode:02d} - {episode_title}{ext}",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "movie_preview" in data
    assert "tv_preview" in data
    assert data["movie_template_valid"] is True
    assert data["tv_template_valid"] is True
    assert "Inception" in data["movie_preview"]
    assert "Breaking Bad" in data["tv_preview"]


@pytest.mark.asyncio
async def test_template_preview_custom_sample(client: AsyncClient):
    resp = await client.post(
        "/api/organization/templates/preview",
        json={
            "movie_title": "The Matrix",
            "movie_year": 1999,
            "ext": ".mp4",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "The Matrix" in data["movie_preview"]
    assert "1999" in data["movie_preview"]


# ---- Create Plan ----

@pytest.mark.asyncio
async def test_create_plan_empty_root_returns_not_ready(
    client: AsyncClient, media_root_setup, org_root
):
    root, td = media_root_setup
    resp = await client.post(
        "/api/organization/plans",
        json={
            "media_root_id": root.id,
            "organization_root": str(org_root),
            "movie_template": "Movies/{title} ({year})/{title} ({year}){ext}",
            "tv_template": "TV Shows/{show}/Season {season:02d}/{show} - S{season:02d}E{episode:02d}{ext}",
            "collision_policy": "FAIL",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "NOT_READY"
    assert data["total_files"] == 0


@pytest.mark.asyncio
async def test_create_plan_invalid_org_root(client: AsyncClient, media_root_setup):
    root, _ = media_root_setup
    resp = await client.post(
        "/api/organization/plans",
        json={
            "media_root_id": root.id,
            "organization_root": "/nonexistent_very_unlikely/org/path/xyz",
            "movie_template": "Movies/{title}{ext}",
            "tv_template": "TV/{show}{ext}",
            "collision_policy": "FAIL",
        },
    )
    assert resp.status_code == 422


# ---- List Plans ----

@pytest.mark.asyncio
async def test_list_plans_empty(client: AsyncClient):
    resp = await client.get("/api/organization/plans")
    assert resp.status_code == 200
    data = resp.json()
    assert "plans" in data
    assert "total" in data
    assert data["total"] == 0


@pytest.mark.asyncio
async def test_list_plans_after_creation(client: AsyncClient, media_root_setup, org_root):
    root, _ = media_root_setup
    await client.post(
        "/api/organization/plans",
        json={
            "media_root_id": root.id,
            "organization_root": str(org_root),
            "movie_template": "Movies/{title}{ext}",
            "tv_template": "TV/{show}{ext}",
            "collision_policy": "FAIL",
        },
    )
    resp = await client.get("/api/organization/plans")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1


# ---- Get Plan ----

@pytest.mark.asyncio
async def test_get_plan_not_found(client: AsyncClient):
    resp = await client.get("/api/organization/plans/999999")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_plan_detail(client: AsyncClient, media_root_setup, org_root):
    root, _ = media_root_setup
    create_resp = await client.post(
        "/api/organization/plans",
        json={
            "media_root_id": root.id,
            "organization_root": str(org_root),
            "movie_template": "Movies/{title}{ext}",
            "tv_template": "TV/{show}{ext}",
            "collision_policy": "FAIL",
        },
    )
    plan_id = create_resp.json()["id"]

    resp = await client.get(f"/api/organization/plans/{plan_id}/detail")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert data["id"] == plan_id


# ---- Execute Plan (dry_run only — no real FS in API tests) ----

@pytest.mark.asyncio
async def test_execute_plan_requires_confirmed_true(client: AsyncClient, media_root_setup, org_root):
    root, _ = media_root_setup
    create_resp = await client.post(
        "/api/organization/plans",
        json={
            "media_root_id": root.id,
            "organization_root": str(org_root),
            "movie_template": "Movies/{title}{ext}",
            "tv_template": "TV/{show}{ext}",
            "collision_policy": "FAIL",
        },
    )
    plan_id = create_resp.json()["id"]

    # dry_run=False without confirmed=True should be rejected
    resp = await client.post(
        f"/api/organization/plans/{plan_id}/execute",
        json={"dry_run": False, "confirmed": False},
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_execute_plan_dry_run_accepted(client: AsyncClient, media_root_setup, org_root):
    root, _ = media_root_setup
    create_resp = await client.post(
        "/api/organization/plans",
        json={
            "media_root_id": root.id,
            "organization_root": str(org_root),
            "movie_template": "Movies/{title}{ext}",
            "tv_template": "TV/{show}{ext}",
            "collision_policy": "FAIL",
        },
    )
    plan_id = create_resp.json()["id"]

    resp = await client.post(
        f"/api/organization/plans/{plan_id}/execute",
        json={"dry_run": True, "confirmed": False},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["dry_run"] is True


# ---- Plan Items ----

@pytest.mark.asyncio
async def test_get_plan_items_empty(client: AsyncClient, media_root_setup, org_root):
    root, _ = media_root_setup
    create_resp = await client.post(
        "/api/organization/plans",
        json={
            "media_root_id": root.id,
            "organization_root": str(org_root),
            "movie_template": "Movies/{title}{ext}",
            "tv_template": "TV/{show}{ext}",
            "collision_policy": "FAIL",
        },
    )
    plan_id = create_resp.json()["id"]
    resp = await client.get(f"/api/organization/plans/{plan_id}/items")
    assert resp.status_code == 200
    assert resp.json() == []


# ---- Operations ----

@pytest.mark.asyncio
async def test_list_operations_empty(client: AsyncClient):
    resp = await client.get("/api/organization/operations")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_get_operation_not_found(client: AsyncClient):
    resp = await client.get("/api/organization/operations/999999")
    assert resp.status_code == 404


# ---- Delete Plan ----

@pytest.mark.asyncio
async def test_delete_plan(client: AsyncClient, media_root_setup, org_root):
    root, _ = media_root_setup
    create_resp = await client.post(
        "/api/organization/plans",
        json={
            "media_root_id": root.id,
            "organization_root": str(org_root),
            "movie_template": "Movies/{title}{ext}",
            "tv_template": "TV/{show}{ext}",
            "collision_policy": "FAIL",
        },
    )
    plan_id = create_resp.json()["id"]

    del_resp = await client.delete(f"/api/organization/plans/{plan_id}")
    assert del_resp.status_code == 204

    get_resp = await client.get(f"/api/organization/plans/{plan_id}")
    assert get_resp.status_code == 404


# ---- Rollback API ----

@pytest.mark.asyncio
async def test_rollback_operation_not_found(client: AsyncClient):
    resp = await client.post("/api/organization/operations/999999/rollback")
    assert resp.status_code == 422  # RollbackError → 422


@pytest.mark.asyncio
async def test_rollback_plan_not_found(client: AsyncClient):
    resp = await client.post("/api/organization/plans/999999/rollback")
    assert resp.status_code == 404
