"""Thin wrapper around the Ollama client.

Centralizes model selection, JSON-mode coercion, and retry. Agents call into
this module rather than touching `ollama` directly.
"""

from __future__ import annotations

import json
from typing import Any

import ollama
import structlog
from pydantic import BaseModel, ValidationError

from n64_tracker.config import settings

log = structlog.get_logger()

_client = ollama.Client(host=settings.ollama_base_url)


def ensure_model() -> None:
    """Pull the configured model if it's not already present."""
    try:
        existing = {m["name"] for m in _client.list().get("models", [])}
        if settings.ollama_model not in existing:
            log.info("ollama.pull", model=settings.ollama_model)
            _client.pull(settings.ollama_model)
    except Exception as e:  # noqa: BLE001
        log.error("ollama.ensure_model.error", err=str(e))
        raise


def chat_json(system: str, user: str, schema: type[BaseModel]) -> BaseModel | None:
    """Run a chat completion and parse the response as `schema`.

    Returns None on parse failure rather than raising — callers decide how to
    handle low-confidence / malformed model output.
    """
    resp = _client.chat(
        model=settings.ollama_model,
        format="json",
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        options={"temperature": 0.1},
    )
    raw = resp["message"]["content"]
    try:
        data: Any = json.loads(raw)
        return schema.model_validate(data)
    except (json.JSONDecodeError, ValidationError) as e:
        log.warning("ollama.parse_failed", err=str(e), raw=raw[:500])
        return None
