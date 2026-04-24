# FreeCrawl

Free, open-source web scraping API compatible with the Firecrawl API surface. Self-host it on your own machine — no API keys, no rate limits, no cloud bills.

## Features

| Endpoint | What it does |
|---|---|
| `POST /v1/scrape` | Scrape a single URL → clean markdown + metadata |
| `POST /v1/crawl` | BFS-crawl an entire site → async job with polling |
| `POST /v1/map` | Discover all URLs via sitemap or link crawl |
| `POST /v1/extract` | Pull structured data from any page using a local Ollama model |

- JavaScript rendering via Playwright (automatic fallback for SPAs)
- `robots.txt` compliance and per-domain rate limiting
- Optional API key auth
- Auto-generated OpenAPI docs at `/docs`

---

## Requirements

- Python 3.11+
- [Ollama](https://ollama.com) (for `/extract` only)

---

## Installation

### Windows

```powershell
# 1. Clone the repo
git clone https://github.com/Degens-World/FreeCrawl.git
cd FreeCrawl

# 2. Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate

# 3. Install dependencies
pip install -e .

# 4. Install Playwright's Chromium browser
playwright install chromium

# 5. Copy the example env file and edit as needed
copy .env.example .env
```

### Linux / macOS

```bash
# 1. Clone the repo
git clone https://github.com/Degens-World/FreeCrawl.git
cd FreeCrawl

# 2. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 3. Install dependencies
pip install -e .

# 4. Install Playwright's Chromium browser (plus system deps on Linux)
playwright install chromium
playwright install-deps chromium   # Linux only

# 5. Copy the example env file and edit as needed
cp .env.example .env
```

---

## Running the server

```bash
python main.py
```

The API is now live at `http://localhost:8000`.  
Interactive docs: `http://localhost:8000/docs`

---

## Docker (Windows & Linux)

```bash
# Build and start the full stack (API + Redis)
docker compose up --build

# Stop
docker compose down
```

The API will be available at `http://localhost:8000`.

---

## Configuration

Edit `.env` (copy from `.env.example`):

| Variable | Default | Description |
|---|---|---|
| `FREECRAWL_API_KEY` | _(empty)_ | Set to enable API key auth. Leave blank to disable. |
| `FREECRAWL_OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `FREECRAWL_OLLAMA_DEFAULT_MODEL` | `llama3.2` | Default model for `/extract` |
| `FREECRAWL_EXTRACT_MAX_CHARS` | `8000` | Max markdown chars sent to LLM |
| `FREECRAWL_DEFAULT_TIMEOUT` | `30` | Per-page fetch timeout in seconds |
| `FREECRAWL_PLAYWRIGHT_HEADLESS` | `true` | Run browser headless |

When `FREECRAWL_API_KEY` is set, pass it as a header:
```
X-Api-Key: your-key-here
```

---

## API Usage

### Scrape a single page

```bash
curl -X POST http://localhost:8000/v1/scrape \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com"}'
```

**Request options:**

| Field | Type | Default | Description |
|---|---|---|---|
| `url` | string | required | URL to scrape |
| `formats` | list | `["markdown"]` | `"markdown"`, `"html"`, `"links"` |
| `force_js` | bool | `false` | Force Playwright even for static pages |
| `timeout` | int | `30` | Timeout in seconds |

**Response:**
```json
{
  "success": true,
  "markdown": "# Example Domain\n\nThis domain is for use in illustrative examples...",
  "metadata": {
    "title": "Example Domain",
    "description": "",
    "source_url": "https://example.com/",
    "status_code": 200,
    "js_rendered": false,
    "word_count": 42
  }
}
```

---

### Crawl an entire site

Crawling is asynchronous. Start a job, then poll for results.

**Start:**
```bash
curl -X POST http://localhost:8000/v1/crawl \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://docs.example.com",
    "max_depth": 3,
    "limit": 50
  }'
```

Response:
```json
{"success": true, "job_id": "abc123"}
```

**Poll status:**
```bash
curl http://localhost:8000/v1/crawl/abc123
```

```json
{
  "success": true,
  "job_id": "abc123",
  "status": "running",
  "total": 12,
  "pages": [
    {
      "url": "https://docs.example.com/",
      "markdown": "# Welcome\n...",
      "title": "Welcome",
      "word_count": 320,
      "links": ["https://docs.example.com/guide", "..."]
    }
  ]
}
```

**Cancel:**
```bash
curl -X DELETE http://localhost:8000/v1/crawl/abc123
```

**Crawl options:**

| Field | Type | Default | Description |
|---|---|---|---|
| `url` | string | required | Seed URL |
| `max_depth` | int | `3` | Max link depth from seed |
| `limit` | int | `100` | Max pages to crawl |
| `include_paths` | list | `[]` | Regex patterns — only crawl matching paths |
| `exclude_paths` | list | `[]` | Regex patterns — skip matching paths |
| `same_origin` | bool | `true` | Stay on the same domain |
| `delay` | float | `0.5` | Seconds between requests per domain |
| `force_js` | bool | `false` | Use Playwright for every page |

---

### Map a site

Returns a flat list of all URLs without downloading full page content.

```bash
curl -X POST http://localhost:8000/v1/map \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com", "limit": 1000}'
```

```json
{
  "success": true,
  "source": "sitemap",
  "total": 84,
  "links": [
    {"url": "https://example.com/", "lastmod": "2024-01-15", "priority": 1.0},
    {"url": "https://example.com/about", "lastmod": "2024-01-10", "priority": 0.8}
  ]
}
```

`source` is `"sitemap"` when a sitemap was found, `"crawl"` when FreeCrawl fell back to link discovery.

**Options:**

| Field | Type | Default | Description |
|---|---|---|---|
| `url` | string | required | Site root URL |
| `limit` | int | `5000` | Max URLs to return |
| `search` | string | `null` | Filter: only return URLs containing this string |

---

### Extract structured data (requires Ollama)

**Setup Ollama (one time):**

```bash
# Install Ollama from https://ollama.com
# Then pull a model:
ollama pull llama3.2
```

**Extract with a schema:**

```bash
curl -X POST http://localhost:8000/v1/extract \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://news.ycombinator.com",
    "schema": {
      "top_story_title": "title of the #1 story",
      "top_story_points": "points as a number",
      "top_story_url": "URL of the #1 story"
    }
  }'
```

```json
{
  "success": true,
  "data": {
    "top_story_title": "Show HN: FreeCrawl",
    "top_story_points": 312,
    "top_story_url": "https://github.com/Degens-World/FreeCrawl"
  },
  "model": "llama3.2",
  "prompt_chars": 4821
}
```

**Extract with a free-form prompt:**

```bash
curl -X POST http://localhost:8000/v1/extract \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://example.com/product",
    "prompt": "Extract the product name, price, and whether it is in stock."
  }'
```

**Options:**

| Field | Type | Default | Description |
|---|---|---|---|
| `url` | string | required | URL to extract from |
| `schema` | object | `null` | Map of field name → description |
| `prompt` | string | `null` | Free-form extraction instruction |
| `model` | string | config default | Ollama model name (e.g. `mistral`, `qwen2.5`) |

At least one of `schema` or `prompt` is required.

---

## Running tests

```bash
pip install -e ".[dev]"
pytest tests/ -v
```

---

## Project layout

```
freecrawl/
├── api/
│   ├── main.py          # FastAPI app
│   ├── auth.py          # Optional API key guard
│   ├── models.py        # Pydantic request/response models
│   └── routes/
│       ├── scrape.py
│       ├── crawl.py
│       ├── map.py
│       └── extract.py
├── core/
│   ├── fetcher.py       # httpx + Playwright fetch pipeline
│   ├── cleaner.py       # HTML → markdown conversion
│   ├── crawler.py       # BFS crawl engine
│   ├── robots.py        # robots.txt compliance
│   ├── sitemap.py       # Sitemap discovery & parsing
│   ├── extractor.py     # Ollama LLM extraction
│   └── config.py        # Settings from env
├── workers/
│   └── job_store.py     # In-memory async job store
├── tests/
├── main.py              # Entrypoint (uvicorn)
├── docker-compose.yml
└── Dockerfile
```

---

## License

MIT
