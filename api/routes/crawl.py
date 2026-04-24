import asyncio

from fastapi import APIRouter, HTTPException

from api.models import (
    CrawlRequest,
    CrawlStartResponse,
    CrawlStatusResponse,
    CrawledPageModel,
    ErrorResponse,
)
from core.crawler import CrawlConfig, run_crawl
from workers.job_store import create_job, get_job

router = APIRouter()


@router.post(
    "/crawl",
    response_model=CrawlStartResponse,
    summary="Start an async crawl job",
)
async def start_crawl(req: CrawlRequest) -> CrawlStartResponse:
    job = await create_job(str(req.url))
    config = CrawlConfig(
        max_depth=req.max_depth,
        limit=req.limit,
        include_paths=req.include_paths,
        exclude_paths=req.exclude_paths,
        same_origin=req.same_origin,
        delay=req.delay,
        force_js=req.force_js,
    )
    asyncio.create_task(run_crawl(job, config), name=f"crawl-{job.id}")
    return CrawlStartResponse(success=True, job_id=job.id)


@router.get(
    "/crawl/{job_id}",
    response_model=CrawlStatusResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Poll crawl job status and results",
)
async def get_crawl(job_id: str) -> CrawlStatusResponse:
    job = await get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    return CrawlStatusResponse(
        success=True,
        job_id=job.id,
        status=job.status,
        total=job.total,
        pages=[
            CrawledPageModel(
                url=p.url,
                markdown=p.markdown,
                title=p.title,
                description=p.description,
                word_count=p.word_count,
                links=p.links,
            )
            for p in job.pages
        ],
        created_at=job.created_at,
        completed_at=job.completed_at,
        error=job.error,
    )


@router.delete(
    "/crawl/{job_id}",
    response_model=CrawlStartResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Cancel a running crawl job",
)
async def cancel_crawl(job_id: str) -> CrawlStartResponse:
    job = await get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status not in ("pending", "running"):
        raise HTTPException(status_code=400, detail=f"Job is already {job.status}")
    job.request_cancel()
    return CrawlStartResponse(success=True, job_id=job.id)
