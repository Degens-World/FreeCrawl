from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, HttpUrl, Field, model_validator


class ScrapeRequest(BaseModel):
    url: HttpUrl
    formats: list[str] = Field(default=["markdown"], description="markdown | html | links")
    force_js: bool = False
    timeout: int | None = None
    include_raw_html: bool = False


class ScrapeMetadata(BaseModel):
    title: str
    description: str
    og_image: str
    source_url: str
    status_code: int
    js_rendered: bool
    word_count: int


class ScrapeResponse(BaseModel):
    success: bool
    markdown: str | None = None
    html: str | None = None
    links: list[str] | None = None
    metadata: ScrapeMetadata | None = None
    error: str | None = None


class ErrorResponse(BaseModel):
    success: bool = False
    error: str


# --- Crawl models ---

class CrawlRequest(BaseModel):
    url: HttpUrl
    max_depth: int = Field(default=3, ge=1, le=10)
    limit: int = Field(default=100, ge=1, le=1000)
    include_paths: list[str] = Field(default=[], description="Regex patterns to include")
    exclude_paths: list[str] = Field(default=[], description="Regex patterns to exclude")
    same_origin: bool = True
    delay: float = Field(default=0.5, ge=0.0, description="Seconds between requests per domain")
    force_js: bool = False


class CrawledPageModel(BaseModel):
    url: str
    markdown: str
    title: str
    description: str
    word_count: int
    links: list[str]


class CrawlStatusResponse(BaseModel):
    success: bool
    job_id: str
    status: Literal["pending", "running", "completed", "cancelled", "failed"]
    total: int
    pages: list[CrawledPageModel]
    created_at: datetime
    completed_at: datetime | None = None
    error: str | None = None


class CrawlStartResponse(BaseModel):
    success: bool
    job_id: str


# --- Map models ---

class MapRequest(BaseModel):
    url: HttpUrl
    limit: int = Field(default=5000, ge=1, le=50000)
    search: str | None = Field(default=None, description="Filter URLs containing this substring")


class MapLink(BaseModel):
    url: str
    lastmod: str | None = None
    changefreq: str | None = None
    priority: float | None = None


class MapResponse(BaseModel):
    success: bool
    links: list[MapLink]
    total: int
    source: str  # "sitemap" | "crawl"


# --- Extract models ---

class ExtractRequest(BaseModel):
    url: HttpUrl
    schema_: dict[str, Any] | None = Field(default=None, description='Map of field name → description')
    prompt: str | None = Field(default=None, description="Natural language extraction instruction")
    model: str | None = Field(default=None, description="Ollama model name (overrides default)")

    @model_validator(mode="before")
    @classmethod
    def _accept_schema_alias(cls, values: Any) -> Any:
        if isinstance(values, dict) and "schema" in values and "schema_" not in values:
            values = dict(values)
            values["schema_"] = values.pop("schema")
        return values


class ExtractResponse(BaseModel):
    success: bool
    data: dict[str, Any]
    url: str
    model: str
    prompt_chars: int
    error: str | None = None
