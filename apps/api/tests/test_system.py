import pytest


@pytest.mark.asyncio
async def test_system_status_endpoint(client):
    response = await client.get("/api/system/status")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] in ("operational", "degraded")
    assert "database" in data
    assert "redis" in data
    assert "ffmpeg" in data
    assert "ai_provider" in data
    assert "metadata_provider" in data
    assert "job_engine" in data
    assert data["database"]["status"] == "connected"
