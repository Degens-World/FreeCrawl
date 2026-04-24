import asyncio
import pytest
from httpx import AsyncClient, ASGITransport
from api.main import app


@pytest.mark.asyncio
async def test_crawl_start_returns_job_id():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/v1/crawl", json={"url": "https://example.com", "limit": 2})
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "job_id" in data


@pytest.mark.asyncio
async def test_crawl_status_polling():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        start = await client.post("/v1/crawl", json={"url": "https://example.com", "limit": 1})
        job_id = start.json()["job_id"]

        # Poll until done (max 30s)
        for _ in range(30):
            await asyncio.sleep(1)
            status_resp = await client.get(f"/v1/crawl/{job_id}")
            assert status_resp.status_code == 200
            data = status_resp.json()
            if data["status"] in ("completed", "failed", "cancelled"):
                break

    assert data["status"] == "completed"
    assert data["total"] >= 1
    assert len(data["pages"]) >= 1
    assert data["pages"][0]["markdown"]


@pytest.mark.asyncio
async def test_crawl_cancel(slow_site_url):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        start = await client.post(
            "/v1/crawl", json={"url": slow_site_url, "limit": 50, "delay": 0.0}
        )
        job_id = start.json()["job_id"]
        await asyncio.sleep(0.5)  # let it crawl one slow page then cancel

        cancel = await client.delete(f"/v1/crawl/{job_id}")
        assert cancel.status_code == 200
        assert cancel.json()["success"] is True

        status_resp = await client.get(f"/v1/crawl/{job_id}")
        data = status_resp.json()
        assert data["status"] in ("cancelled", "running")  # cancel flag set


@pytest.mark.asyncio
async def test_crawl_job_not_found():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/v1/crawl/nonexistent-id")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_crawl_invalid_url():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/v1/crawl", json={"url": "not-a-url"})
    assert resp.status_code == 422
