"""Extract endpoint tests. Ollama calls are mocked so no local server is needed."""
import json
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient, ASGITransport

from api.main import app


def _mock_ollama_response(data: dict) -> AsyncMock:
    """Return a mock that makes _call_ollama return the given dict as JSON."""
    async def fake_call(prompt: str, model: str) -> str:
        return json.dumps(data)

    return fake_call


@pytest.mark.asyncio
async def test_extract_with_schema():
    expected = {"title": "Example Domain", "description": "for illustrative purposes"}

    with patch("core.extractor._call_ollama", side_effect=_mock_ollama_response(expected)):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(
                "/v1/extract",
                json={
                    "url": "https://example.com",
                    "schema": {"title": "page title", "description": "short description"},
                },
            )

    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["data"] == expected
    assert data["model"]
    assert data["prompt_chars"] > 0


@pytest.mark.asyncio
async def test_extract_with_prompt_only():
    expected = {"summary": "A simple example page"}

    with patch("core.extractor._call_ollama", side_effect=_mock_ollama_response(expected)):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(
                "/v1/extract",
                json={"url": "https://example.com", "prompt": "Summarise this page in one sentence."},
            )

    assert resp.status_code == 200
    assert resp.json()["data"] == expected


@pytest.mark.asyncio
async def test_extract_no_schema_no_prompt():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/v1/extract", json={"url": "https://example.com"})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_extract_invalid_url():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/v1/extract", json={"url": "not-a-url", "prompt": "extract something"}
        )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_extract_ollama_unavailable():
    """When Ollama is unreachable the endpoint returns 400 with a helpful message."""
    # Don't mock — let it try to connect and fail (Ollama not running in tests)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/v1/extract",
            json={"url": "https://example.com", "prompt": "extract the title"},
        )
    assert resp.status_code == 400
    assert "ollama" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_extract_model_override():
    expected = {"price": "9.99"}

    with patch("core.extractor._call_ollama", side_effect=_mock_ollama_response(expected)) as mock:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(
                "/v1/extract",
                json={
                    "url": "https://example.com",
                    "schema": {"price": "product price"},
                    "model": "mistral",
                },
            )
        assert resp.status_code == 200
        assert resp.json()["model"] == "mistral"
