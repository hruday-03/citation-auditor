"""The only module that talks to an LLM provider (currently Gemini, free tier).

To swap providers, reimplement `generate_json` here; nothing else changes.
Its contract: (prompt, JSON schema) in, parsed dict out.

Calls are cached through the same HttpCache as the arXiv lookups, under a
synthetic URL key derived from model + prompt + schema. The API key is sent in
a header, so it never appears in the cache key.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.request
from typing import Callable

from citation_auditor.cache import USER_AGENT, HttpCache

DEFAULT_MODEL = "gemini-2.5-flash"  # override with GEMINI_MODEL; check it is still on the free tier
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MIN_SECONDS_BETWEEN_REQUESTS = 6.0  # ~10 requests/minute; conservative guess at the free-tier limit

# A poster takes (url, headers, json payload) and returns the body of a successful response, or raises.
Poster = Callable[[str, dict, dict], str]


class LLMConfigError(RuntimeError):
    pass


def default_post(url: str, headers: dict, payload: dict, timeout: float = 60.0) -> str:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT, **headers},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Gemini API returned HTTP {e.code}: {error_body}"
        ) from e


_last_live_call = 0.0


def polite_post(url: str, headers: dict, payload: dict) -> str:
    """default_post with a minimum gap between live calls (free-tier requests/minute). Only runs on a cache miss."""
    global _last_live_call
    gap = float(os.environ.get("GEMINI_MIN_SECONDS") or MIN_SECONDS_BETWEEN_REQUESTS)
    wait = gap - (time.monotonic() - _last_live_call)
    if wait > 0:
        time.sleep(wait)
    try:
        return default_post(url, headers, payload)
    finally:
        _last_live_call = time.monotonic()


def _extract_json(body: str) -> dict:
    """Pull the model's JSON text out of Gemini's response envelope. Raises ValueError if malformed."""
    try:
        text = json.loads(body)["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(text)
    except (KeyError, IndexError, TypeError) as e:  # e.g. safety block: no candidates
        raise ValueError(f"unexpected Gemini response shape: {e!r}") from e


def generate_json(
    prompt: str,
    schema: dict,
    cache: HttpCache | None = None,
    post: Poster = polite_post,
) -> dict:
    model = os.environ.get("GEMINI_MODEL") or DEFAULT_MODEL
    digest = hashlib.sha256(json.dumps([model, prompt, schema], sort_keys=True).encode()).hexdigest()
    cache_url = f"gemini://{model}/{digest}"
    cache = cache or HttpCache()

    body = cache.get(cache_url)
    if body is None:
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            raise LLMConfigError("GEMINI_API_KEY is not set (see .env.example)")
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseSchema": schema,
                "temperature": 0,
            },
        }
        body = post(ENDPOINT.format(model=model), {"x-goog-api-key": key}, payload)
        result = _extract_json(body)  # parse first: a 200 with garbage must not be cached
        cache.put(cache_url, body)
        return result
    return _extract_json(body)
