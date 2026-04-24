"""robots.txt fetching and compliance with per-domain caching."""
from __future__ import annotations

import asyncio
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

_cache: dict[str, RobotFileParser] = {}
_locks: dict[str, asyncio.Lock] = {}
_LOCK = asyncio.Lock()

UA = "FreeCrawl"


async def is_allowed(url: str) -> bool:
    parsed = urlparse(url)
    base = f"{parsed.scheme}://{parsed.netloc}"

    async with _LOCK:
        if base not in _locks:
            _locks[base] = asyncio.Lock()
    lock = _locks[base]

    async with lock:
        if base not in _cache:
            _cache[base] = await _fetch_robots(base)

    return _cache[base].can_fetch(UA, url)


async def _fetch_robots(base: str) -> RobotFileParser:
    rp = RobotFileParser()
    robots_url = f"{base}/robots.txt"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(robots_url)
            if resp.status_code == 200:
                rp.parse(resp.text.splitlines())
            elif resp.status_code in (401, 403):
                rp.disallow_all = True
            elif 400 <= resp.status_code < 500:
                rp.allow_all = True  # 404 → no robots.txt → allow all
    except Exception:
        rp.allow_all = True  # unreachable → allow everything
    return rp
