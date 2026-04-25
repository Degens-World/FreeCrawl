"""Fetches raw HTML for a URL via httpx (fast path) or Playwright (JS fallback)."""
import asyncio
import re
from dataclasses import dataclass

import httpx
from playwright.async_api import async_playwright

from core.config import settings

_JS_SIGNALS = re.compile(
    r"(application/json|__NEXT_DATA__|__nuxt__|ng-app|v-app|react-root|ember-application)",
    re.IGNORECASE,
)

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; FreeCrawl/0.1; +https://github.com/freecrawl/freecrawl)"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


@dataclass
class FetchResult:
    url: str
    html: str
    status_code: int
    js_rendered: bool
    error: str | None = None


async def fetch(url: str, force_js: bool = False, timeout: int | None = None) -> FetchResult:
    t = timeout or settings.default_timeout
    try:
        result = await _fetch_plain(url, t)
        if not force_js and not _needs_js(result.html):
            return result
    except Exception as exc:
        if not force_js:
            return FetchResult(url=url, html="", status_code=0, js_rendered=False, error=str(exc))
        result = None

    return await _fetch_playwright(url, t)


async def _fetch_plain(url: str, timeout: int) -> FetchResult:
    async with httpx.AsyncClient(
        headers=BROWSER_HEADERS,
        follow_redirects=True,
        timeout=timeout,
    ) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        return FetchResult(
            url=str(resp.url),
            html=resp.text,
            status_code=resp.status_code,
            js_rendered=False,
        )


async def _fetch_playwright(url: str, timeout: int) -> FetchResult:
    # Outer try catches browser-launch failures and cleanup errors.
    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=settings.playwright_headless)
            try:
                page = await browser.new_page(extra_http_headers=BROWSER_HEADERS)
                # "load" is reliable; "networkidle" never fires on sites with WebSockets/polling.
                await page.goto(url, wait_until="load", timeout=timeout * 1000)
                await asyncio.sleep(1.0)  # let JS settle after initial load
                html = await page.content()
                final_url = page.url
                return FetchResult(url=final_url, html=html, status_code=200, js_rendered=True)
            except Exception as exc:
                return FetchResult(url=url, html="", status_code=0, js_rendered=True, error=str(exc))
            finally:
                await browser.close()
    except Exception as exc:
        return FetchResult(url=url, html="", status_code=0, js_rendered=True, error=str(exc))


def _needs_js(html: str) -> bool:
    """Heuristic: body is nearly empty or has strong SPA signals."""
    body_text = re.sub(r"<[^>]+>", "", html).strip()
    if len(body_text) < 200:
        return True
    return bool(_JS_SIGNALS.search(html))
