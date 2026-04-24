from fastapi import APIRouter, HTTPException

from api.models import ExtractRequest, ExtractResponse, ErrorResponse
from core.cleaner import clean
from core.extractor import extract
from core.fetcher import fetch

router = APIRouter()


@router.post(
    "/extract",
    response_model=ExtractResponse,
    responses={400: {"model": ErrorResponse}},
    summary="Extract structured data from a URL using a local Ollama model",
)
async def extract_data(req: ExtractRequest) -> ExtractResponse:
    if not req.schema_ and not req.prompt:
        raise HTTPException(
            status_code=422,
            detail="Provide at least one of 'schema' or 'prompt'.",
        )

    url = str(req.url)
    fetch_result = await fetch(url)
    if fetch_result.error or not fetch_result.html:
        raise HTTPException(
            status_code=400,
            detail=fetch_result.error or "Empty response from target URL",
        )

    cleaned = clean(fetch_result.html, base_url=fetch_result.url)

    result = await extract(
        markdown=cleaned.markdown,
        schema=req.schema_,
        prompt=req.prompt,
        model=req.model,
    )

    if result.error:
        raise HTTPException(status_code=400, detail=result.error)

    return ExtractResponse(
        success=True,
        data=result.data,
        url=fetch_result.url,
        model=result.model,
        prompt_chars=result.prompt_chars,
    )
