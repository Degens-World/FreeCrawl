"""In-memory job store. Swap this module for a Redis-backed one in Phase 3+."""
from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal

JobStatus = Literal["pending", "running", "completed", "cancelled", "failed"]


@dataclass
class CrawledPage:
    url: str
    markdown: str
    title: str
    description: str
    word_count: int
    links: list[str] = field(default_factory=list)


@dataclass
class CrawlJob:
    id: str
    status: JobStatus
    seed_url: str
    total: int
    pages: list[CrawledPage] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: datetime | None = None
    error: str | None = None
    _cancel_event: asyncio.Event = field(default_factory=asyncio.Event, repr=False)

    def request_cancel(self) -> None:
        self._cancel_event.set()

    @property
    def cancel_requested(self) -> bool:
        return self._cancel_event.is_set()


_store: dict[str, CrawlJob] = {}
_lock = asyncio.Lock()


async def create_job(seed_url: str) -> CrawlJob:
    job = CrawlJob(id=str(uuid.uuid4()), status="pending", seed_url=seed_url, total=0)
    async with _lock:
        _store[job.id] = job
    return job


async def get_job(job_id: str) -> CrawlJob | None:
    async with _lock:
        return _store.get(job_id)


async def update_job(job: CrawlJob) -> None:
    async with _lock:
        _store[job.id] = job
