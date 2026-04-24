import pytest
from httpx import AsyncClient, ASGITransport
from api.main import app


@pytest.mark.asyncio
async def test_health():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_scrape_basic():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/v1/scrape", json={"url": "https://example.com"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "markdown" in data
    assert len(data["markdown"]) > 50


@pytest.mark.asyncio
async def test_scrape_invalid_url():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/v1/scrape", json={"url": "not-a-url"})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_scrape_with_links():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/v1/scrape",
            json={"url": "https://example.com", "formats": ["markdown", "links"]},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data["links"], list)
