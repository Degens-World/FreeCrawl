"""Converts raw HTML into clean markdown and extracts page metadata."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from markdownify import markdownify as md

# Tags that are pure chrome — strip entirely
_STRIP_TAGS = {
    "script", "style", "noscript", "nav", "header", "footer",
    "aside", "form", "button", "iframe", "svg", "canvas",
    "figure",  # often decorative; alt text preserved via img handling below
}

_META_PROPS = ("og:title", "og:description", "og:image", "twitter:title", "twitter:description")


@dataclass
class CleanResult:
    markdown: str
    title: str
    description: str
    og_image: str
    links: list[str] = field(default_factory=list)
    word_count: int = 0


def clean(html: str, base_url: str = "") -> CleanResult:
    soup = BeautifulSoup(html, "lxml")

    meta = _extract_meta(soup)
    links = _extract_links(soup, base_url)

    for tag in soup(list(_STRIP_TAGS)):
        tag.decompose()

    # Resolve relative URLs so markdown output has absolute image/link srcs
    if base_url:
        _absolutize_urls(soup, base_url)

    # Try readability-style main content extraction first
    content_html = _extract_main(soup)

    # strip=['a'] drops anchor tags but keeps their text; can't combine with convert
    markdown = md(
        content_html,
        heading_style="ATX",
        bullets="-",
        strip=["a"],
    )
    markdown = _collapse_whitespace(markdown)

    return CleanResult(
        markdown=markdown,
        title=meta.get("title", ""),
        description=meta.get("description", ""),
        og_image=meta.get("og:image", ""),
        links=links,
        word_count=len(markdown.split()),
    )


def _extract_meta(soup: BeautifulSoup) -> dict[str, str]:
    result: dict[str, str] = {}

    tag = soup.find("title")
    if tag:
        result["title"] = tag.get_text(strip=True)

    for m in soup.find_all("meta"):
        name = m.get("name") or m.get("property") or ""
        content = m.get("content", "")
        if not content:
            continue
        name_lower = name.lower()
        if name_lower in ("description",):
            result.setdefault("description", content)
        for prop in _META_PROPS:
            if name_lower == prop:
                result[prop] = content

    return result


def _extract_links(soup: BeautifulSoup, base_url: str) -> list[str]:
    links = []
    base = urlparse(base_url)
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith(("#", "mailto:", "javascript:")):
            continue
        absolute = urljoin(base_url, href)
        parsed = urlparse(absolute)
        # Keep same-scheme http/https links only
        if parsed.scheme in ("http", "https"):
            links.append(absolute)
    return list(dict.fromkeys(links))  # deduplicate preserving order


def _absolutize_urls(soup: BeautifulSoup, base_url: str) -> None:
    for tag in soup.find_all("img", src=True):
        tag["src"] = urljoin(base_url, tag["src"])
    for tag in soup.find_all("a", href=True):
        tag["href"] = urljoin(base_url, tag["href"])


def _extract_main(soup: BeautifulSoup) -> str:
    """Return the best candidate for main content as an HTML string."""
    for selector in ("main", "article", '[role="main"]', "#content", "#main", ".content", ".post"):
        candidate = soup.select_one(selector)
        if candidate:
            return str(candidate)
    # Fallback: entire body
    body = soup.find("body")
    return str(body) if body else str(soup)


def _collapse_whitespace(text: str) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return text.strip()
