"""LLM-powered structured data extraction via Ollama."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

import httpx

from core.config import settings


@dataclass
class ExtractionResult:
    data: dict[str, Any]
    model: str
    prompt_chars: int
    error: str | None = None


async def extract(
    markdown: str,
    schema: dict[str, Any] | None = None,
    prompt: str | None = None,
    model: str | None = None,
) -> ExtractionResult:
    model = model or settings.ollama_default_model
    content = markdown[: settings.extract_max_chars]

    user_prompt = _build_prompt(content, schema, prompt)

    try:
        raw = await _call_ollama(user_prompt, model)
        data = _parse_json(raw)
        return ExtractionResult(data=data, model=model, prompt_chars=len(user_prompt))
    except OllamaError as exc:
        return ExtractionResult(data={}, model=model, prompt_chars=len(user_prompt), error=str(exc))


def _build_prompt(content: str, schema: dict | None, prompt: str | None) -> str:
    parts: list[str] = []

    if schema:
        field_lines = "\n".join(
            f'  - "{k}": {v}' for k, v in schema.items()
        )
        parts.append(
            f"Extract the following fields from the content and return them as a JSON object:\n{field_lines}"
        )

    if prompt:
        parts.append(prompt)

    if not parts:
        parts.append("Summarize the key information from the content as a JSON object.")

    parts.append("Return ONLY valid JSON. Do not include markdown fences or explanation.")
    parts.append(f"\n---\nCONTENT:\n{content}")
    return "\n\n".join(parts)


async def _call_ollama(prompt: str, model: str) -> str:
    url = f"{settings.ollama_base_url.rstrip('/')}/api/chat"
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "format": "json",
        "options": {"temperature": 0},
    }
    try:
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(url, json=payload)
        if resp.status_code != 200:
            raise OllamaError(f"Ollama returned HTTP {resp.status_code}: {resp.text[:200]}")
        body = resp.json()
        return body["message"]["content"]
    except httpx.ConnectError:
        raise OllamaError(
            f"Cannot connect to Ollama at {settings.ollama_base_url}. "
            "Make sure Ollama is running (`ollama serve`) and the model is pulled "
            f"(`ollama pull {model}`)."
        )
    except httpx.TimeoutException:
        raise OllamaError("Ollama request timed out (120s). Try a smaller model or shorter content.")


def _parse_json(raw: str) -> dict[str, Any]:
    raw = raw.strip()
    # Strip markdown fences if the model ignored our instruction
    raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"\s*```$", "", raw)
    try:
        result = json.loads(raw)
        if isinstance(result, dict):
            return result
        return {"result": result}
    except json.JSONDecodeError as exc:
        raise OllamaError(f"Model returned invalid JSON: {exc}. Raw: {raw[:200]}")


class OllamaError(Exception):
    pass
