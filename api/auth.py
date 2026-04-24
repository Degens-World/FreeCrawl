"""Optional API key auth — disabled when FREECRAWL_API_KEY is not set."""
from fastapi import Header, HTTPException
from core.config import settings


async def verify_api_key(x_api_key: str | None = Header(default=None)) -> None:
    if not settings.api_key:
        return  # auth disabled
    if x_api_key != settings.api_key:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")
