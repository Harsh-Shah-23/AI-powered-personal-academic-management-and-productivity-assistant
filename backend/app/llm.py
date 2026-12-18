"""
OpenAI-compatible LLM client.

The client is configured entirely from environment variables or the server-side
settings table (never hardcoded). Responses are used only as prose wrapped
around server-computed data; the app never asks the model to invent marks or
dates. If no endpoint/key is configured, callers must use the local analysis
mode instead of the LLM.
"""

from __future__ import annotations

import json
from typing import Any

import httpx

from . import config


class LLMUnavailable(RuntimeError):
    pass


def _settings(conn) -> dict[str, str]:
    from .db import fetch_all

    return {row["key"]: row["value"] for row in fetch_all(conn, "SELECT key, value FROM settings")}


def resolve_llm_config(conn) -> dict:
    """Merge environment defaults with stored settings; never log the key."""
    stored = _settings(conn)
    base_url = (stored.get("llm_base_url") or config.LLM_BASE_URL).rstrip("/")
    model = stored.get("llm_model") or config.LLM_MODEL
    api_key = stored.get("llm_api_key") or config.LLM_API_KEY
    enabled = stored.get("llm_enabled")
    if enabled is None:
        enabled = config.LLM_ENABLED
    else:
        enabled = enabled.strip().lower() in {"1", "true", "yes", "on"}
    return {
        "base_url": base_url,
        "model": model,
        "api_key": api_key or None,
        "enabled": bool(enabled),
        "timeout": config.LLM_TIMEOUT,
        "temperature": config.LLM_TEMPERATURE,
    }


def llm_status(conn) -> dict:
    cfg = resolve_llm_config(conn)
    return {
        "enabled": cfg["enabled"],
        "configured": bool(cfg["api_key"]),
        "base_url": cfg["base_url"],
        "model": cfg["model"],
        "mode": "llm" if (cfg["enabled"] and cfg["api_key"]) else "local",
        "note": (
            "Using your configured LLM."
            if cfg["enabled"] and cfg["api_key"]
            else "LLM not configured — using local analysis (no AI prose)."
        ),
    }


async def chat_completion(
    conn,
    messages: list[dict[str, str]],
    *,
    max_tokens: int = 700,
    timeout: float | None = None,
) -> str:
    """Call the configured OpenAI-compatible chat completions endpoint."""
    cfg = resolve_llm_config(conn)
    if not (cfg["enabled"] and cfg["api_key"]):
        raise LLMUnavailable("LLM is not configured (missing API key or disabled).")
    url = f"{cfg['base_url']}/chat/completions"
    headers = {
        "Authorization": f"Bearer {cfg['api_key']}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": cfg["model"],
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": cfg["temperature"],
    }
    try:
        async with httpx.AsyncClient(timeout=timeout or cfg["timeout"]) as client:
            resp = await client.post(url, headers=headers, json=payload)
    except httpx.HTTPError as exc:
        raise LLMUnavailable(f"Network error contacting LLM: {exc.__class__.__name__}") from exc
    if resp.status_code != 200:
        # Do not echo the request body (contains the key); surface status + a safe snippet.
        snippet = resp.text[:300].replace(cfg["api_key"], "***")
        raise LLMUnavailable(f"LLM returned HTTP {resp.status_code}: {snippet}")
    try:
        data = resp.json()
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise LLMUnavailable("Unexpected LLM response format.") from exc