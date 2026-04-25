from fastapi import APIRouter, HTTPException
from api.models import ScrapeRequest, ScrapeResponse, ScrapeMetadata, ErrorResponse
from core.fetcher import fetch
from core.cleaner import clean

router = APIRouter()


@router.post(
    "/scrape",
    response_model=ScrapeResponse,
    responses={400: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Scrape a single URL and return clean markdown",
)
async def scrape(req: ScrapeRequest) -> ScrapeResponse:
    url = str(req.url)

    try:
        fetch_result = await fetch(url, force_js=req.force_js, timeout=req.timeout)

        if fetch_result.error:
            raise HTTPException(status_code=400, detail=fetch_result.error)

        if not fetch_result.html:
            raise HTTPException(status_code=400, detail="Empty response from target URL")

        cleaned = clean(fetch_result.html, base_url=fetch_result.url)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return ScrapeResponse(
        success=True,
        markdown=cleaned.markdown if "markdown" in req.formats else None,
        html=fetch_result.html if "html" in req.formats or req.include_raw_html else None,
        links=cleaned.links if "links" in req.formats else None,
        metadata=ScrapeMetadata(
            title=cleaned.title,
            description=cleaned.description,
            og_image=cleaned.og_image,
            source_url=fetch_result.url,
            status_code=fetch_result.status_code,
            js_rendered=fetch_result.js_rendered,
            word_count=cleaned.word_count,
        ),
    )
