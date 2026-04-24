from fastapi import APIRouter, HTTPException

from api.models import MapLink, MapRequest, MapResponse, ErrorResponse
from core.sitemap import discover

router = APIRouter()


@router.post(
    "/map",
    response_model=MapResponse,
    responses={400: {"model": ErrorResponse}},
    summary="Discover all URLs on a site via sitemap or link crawl",
)
async def map_site(req: MapRequest) -> MapResponse:
    result = await discover(str(req.url), limit=req.limit)

    links = [
        MapLink(
            url=entry.url,
            lastmod=entry.lastmod,
            changefreq=entry.changefreq,
            priority=entry.priority,
        )
        for entry in result.urls
    ]

    if req.search:
        links = [lnk for lnk in links if req.search in lnk.url]

    if not links:
        raise HTTPException(status_code=400, detail="No URLs discovered for the given site")

    return MapResponse(success=True, links=links, total=len(links), source=result.source)
