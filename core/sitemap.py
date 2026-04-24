"""Sitemap discovery and parsing. Falls back to shallow link crawl if no sitemap exists."""
from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse
from xml.etree import ElementTree as ET

import httpx

_NS = {
    "sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
    "news": "http://www.google.com/schemas/sitemap-news/0.9",
    "image": "http://www.google.com/schemas/sitemap-image/1.1",
}
_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; FreeCrawl/0.1; +https://github.com/freecrawl/freecrawl)"
}
_TIMEOUT = 15


@dataclass
class SitemapEntry:
    url: str
    lastmod: str | None = None
    changefreq: str | None = None
    priority: float | None = None


@dataclass
class SitemapResult:
    urls: list[SitemapEntry] = field(default_factory=list)
    source: str = "sitemap"  # "sitemap" | "robots" | "crawl"


async def discover(base_url: str, limit: int = 5000) -> SitemapResult:
    """Return all URLs for the site rooted at base_url."""
    origin = _origin(base_url)

    # 1. Try sitemaps listed in robots.txt
    sitemap_urls = await _sitemaps_from_robots(origin)

    # 2. Fall back to conventional locations
    if not sitemap_urls:
        sitemap_urls = [
            f"{origin}/sitemap_index.xml",
            f"{origin}/sitemap.xml",
            f"{origin}/sitemap-index.xml",
        ]

    entries: list[SitemapEntry] = []
    visited_sitemaps: set[str] = set()

    for sm_url in sitemap_urls:
        if len(entries) >= limit:
            break
        await _parse_sitemap(sm_url, entries, visited_sitemaps, limit)

    if entries:
        return SitemapResult(urls=entries[:limit], source="sitemap")

    # 3. No sitemap found — shallow link crawl (depth-1)
    crawl_entries = await _link_crawl(base_url, origin, limit)
    return SitemapResult(urls=crawl_entries[:limit], source="crawl")


async def _sitemaps_from_robots(origin: str) -> list[str]:
    try:
        async with httpx.AsyncClient(headers=_HEADERS, timeout=_TIMEOUT) as client:
            resp = await client.get(f"{origin}/robots.txt")
        if resp.status_code != 200:
            return []
        urls = []
        for line in resp.text.splitlines():
            if line.lower().startswith("sitemap:"):
                url = line.split(":", 1)[1].strip()
                if url:
                    urls.append(url)
        return urls
    except Exception:
        return []


async def _parse_sitemap(
    url: str,
    entries: list[SitemapEntry],
    visited: set[str],
    limit: int,
) -> None:
    if url in visited or len(entries) >= limit:
        return
    visited.add(url)

    try:
        async with httpx.AsyncClient(headers=_HEADERS, timeout=_TIMEOUT, follow_redirects=True) as client:
            resp = await client.get(url)
        if resp.status_code != 200:
            return
        root = ET.fromstring(resp.text)
    except Exception:
        return

    tag = root.tag.split("}")[-1] if "}" in root.tag else root.tag

    if tag == "sitemapindex":
        # Recurse into each child sitemap
        for loc in root.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc"):
            if len(entries) >= limit:
                break
            await _parse_sitemap(loc.text.strip(), entries, visited, limit)
    else:
        # Regular sitemap — extract <url> entries
        for url_el in root.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}url"):
            if len(entries) >= limit:
                break
            loc = url_el.findtext("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")
            if not loc:
                continue
            lastmod = url_el.findtext("{http://www.sitemaps.org/schemas/sitemap/0.9}lastmod")
            changefreq = url_el.findtext("{http://www.sitemaps.org/schemas/sitemap/0.9}changefreq")
            priority_str = url_el.findtext("{http://www.sitemaps.org/schemas/sitemap/0.9}priority")
            try:
                priority = float(priority_str) if priority_str else None
            except ValueError:
                priority = None
            entries.append(SitemapEntry(
                url=loc.strip(),
                lastmod=lastmod.strip() if lastmod else None,
                changefreq=changefreq.strip() if changefreq else None,
                priority=priority,
            ))


async def _link_crawl(base_url: str, origin: str, limit: int) -> list[SitemapEntry]:
    """Depth-1 link crawl: fetch base_url and extract all same-origin links."""
    from core.fetcher import fetch
    from core.cleaner import clean

    result = await fetch(base_url)
    if result.error or not result.html:
        return []

    cleaned = clean(result.html, base_url=result.url)
    seen: set[str] = {base_url}
    entries = [SitemapEntry(url=base_url)]

    for link in cleaned.links:
        if len(entries) >= limit:
            break
        if _origin(link) != origin:
            continue
        if link not in seen:
            seen.add(link)
            entries.append(SitemapEntry(url=link))

    return entries


def _origin(url: str) -> str:
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}"
