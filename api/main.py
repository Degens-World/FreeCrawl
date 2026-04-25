import logging

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from api.auth import verify_api_key
from api.routes import scrape, crawl, map as map_route, extract
from core.config import settings

logging.basicConfig(level=settings.log_level)

app = FastAPI(
    title="FreeCrawl",
    description="Free open-source Firecrawl-compatible web scraping API",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    scrape.router,
    prefix="/v1",
    tags=["scrape"],
    dependencies=[Depends(verify_api_key)],
)

app.include_router(
    crawl.router,
    prefix="/v1",
    tags=["crawl"],
    dependencies=[Depends(verify_api_key)],
)

app.include_router(
    map_route.router,
    prefix="/v1",
    tags=["map"],
    dependencies=[Depends(verify_api_key)],
)

app.include_router(
    extract.router,
    prefix="/v1",
    tags=["extract"],
    dependencies=[Depends(verify_api_key)],
)


app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", include_in_schema=False)
async def ui():
    return FileResponse("static/index.html")


@app.get("/health", tags=["system"])
async def health() -> dict:
    return {"status": "ok", "version": "0.1.0"}
