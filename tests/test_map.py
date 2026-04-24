import pytest
from httpx import AsyncClient, ASGITransport
from api.main import app


@pytest.mark.asyncio
async def test_map_returns_links():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/v1/map", json={"url": "https://example.com"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["total"] >= 1
    assert isinstance(data["links"], list)
    assert data["source"] in ("sitemap", "crawl")
    assert all("url" in lnk for lnk in data["links"])


@pytest.mark.asyncio
async def test_map_sitemap_source(slow_site_url):
    """Mock server serves /robots.txt with no Sitemap: directive → falls back to crawl."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/v1/map", json={"url": slow_site_url})
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["source"] in ("sitemap", "crawl")
    assert data["total"] >= 1


@pytest.mark.asyncio
async def test_map_search_filter():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/v1/map", json={"url": "https://example.com", "search": "example"}
        )
    assert resp.status_code == 200
    data = resp.json()
    assert all("example" in lnk["url"] for lnk in data["links"])


@pytest.mark.asyncio
async def test_map_invalid_url():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/v1/map", json={"url": "not-a-url"})
    assert resp.status_code == 422
