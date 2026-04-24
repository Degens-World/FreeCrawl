"""BFS web crawler. Runs as an asyncio task; updates a CrawlJob in-place."""
from __future__ import annotations

import re
from collections import deque
from datetime import datetime, timezone
from urllib.parse import urlparse, urlunparse

import tldextract
from aiolimiter import AsyncLimiter

from core.cleaner import clean
from core.fetcher import fetch
from core.robots import is_allowed
from workers.job_store import CrawlJob, CrawledPage, update_job


class CrawlConfig:
    def __init__(
        self,
        max_depth: int = 3,
        limit: int = 100,
        include_paths: list[str] | None = None,
        exclude_paths: list[str] | None = None,
        same_origin: bool = True,
        delay: float = 0.5,
        force_js: bool = False,
    ):
        self.max_depth = max_depth
        self.limit = limit
        self.include_paths = [re.compile(p) for p in (include_paths or [])]
        self.exclude_paths = [re.compile(p) for p in (exclude_paths or [])]
        self.same_origin = same_origin
        self.delay = delay
        self.force_js = force_js


def _make_limiter(delay: float) -> AsyncLimiter:
    rate = 1 / max(delay, 0.1)
    return AsyncLimiter(rate, 1)


def _origin(url: str) -> str:
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}"


def _normalize(url: str) -> str:
    p = urlparse(url)
    # Drop fragment, normalize path
    return urlunparse((p.scheme, p.netloc, p.path.rstrip("/") or "/", "", p.query, ""))


def _matches_any(url: str, patterns: list[re.Pattern]) -> bool:
    path = urlparse(url).path
    return any(p.search(path) for p in patterns)


async def run_crawl(job: CrawlJob, config: CrawlConfig) -> None:
    seed = job.seed_url
    origin = _origin(seed)

    visited: set[str] = set()
    limiters: dict[str, AsyncLimiter] = {}
    queue: deque[tuple[str, int]] = deque()
    queue.append((_normalize(seed), 0))

    job.status = "running"
    await update_job(job)

    try:
        while queue:
            if job.cancel_requested:
                job.status = "cancelled"
                return

            if len(job.pages) >= config.limit:
                break

            url, depth = queue.popleft()
            norm = _normalize(url)

            if norm in visited:
                continue
            visited.add(norm)

            if depth > config.max_depth:
                continue

            if config.same_origin and _origin(url) != origin:
                continue

            if config.include_paths and not _matches_any(url, config.include_paths):
                continue

            if config.exclude_paths and _matches_any(url, config.exclude_paths):
                continue

            if not await is_allowed(url):
                continue

            domain = tldextract.extract(url).top_domain_under_public_suffix or urlparse(url).netloc
            if domain not in limiters:
                limiters[domain] = _make_limiter(config.delay)

            async with limiters[domain]:
                result = await fetch(url, force_js=config.force_js)

            if result.error or not result.html:
                continue

            cleaned = clean(result.html, base_url=result.url)

            page = CrawledPage(
                url=result.url,
                markdown=cleaned.markdown,
                title=cleaned.title,
                description=cleaned.description,
                word_count=cleaned.word_count,
                links=cleaned.links,
            )
            job.pages.append(page)
            job.total = len(job.pages)
            await update_job(job)

            if depth < config.max_depth:
                for link in cleaned.links:
                    norm_link = _normalize(link)
                    if norm_link not in visited:
                        queue.append((link, depth + 1))

        job.status = "completed"

    except Exception as exc:
        job.status = "failed"
        job.error = str(exc)

    finally:
        job.completed_at = datetime.now(timezone.utc)
        await update_job(job)
