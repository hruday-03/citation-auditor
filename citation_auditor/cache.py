"""SQLite-backed cache for HTTP GET responses.

The cache works at the HTTP layer (URL in, response body out), not at the
level of a particular API. So any client (arXiv now, Semantic Scholar /
OpenAlex later) can use it without changes.

We store the raw response body rather than parsed objects. If a parser has a
bug, or we decide later we need another field, we re-parse what's already on
disk instead of hitting the API again.

Only successful responses get stored. A failed fetch raises, and nothing is
written. This matters for a citation checker: a timeout that got cached would
become a permanent false "NOT_FOUND".
"""

from __future__ import annotations

import os
import sqlite3
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

DEFAULT_CACHE_PATH = ".cache/http_cache.sqlite"
USER_AGENT = "citation-auditor/0.1"

# A fetcher takes a URL and returns the body of a successful response, or raises.
Fetcher = Callable[[str], str]


def cache_key(url: str) -> str:
    """Canonical form of a URL: query params sorted, so the same request always gets the same key."""
    parts = urlsplit(url)
    query = urlencode(sorted(parse_qsl(parts.query, keep_blank_values=True)))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))


class HttpCache:
    def __init__(self, path: str | os.PathLike | None = None):
        path = Path(path or os.environ.get("CITATION_CACHE_PATH", DEFAULT_CACHE_PATH))
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._conn = sqlite3.connect(path)
        self._conn.execute(
            """CREATE TABLE IF NOT EXISTS responses (
                   key        TEXT PRIMARY KEY,
                   url        TEXT NOT NULL,
                   body       TEXT NOT NULL,
                   fetched_at TEXT NOT NULL
               )"""
        )
        self._conn.commit()

    def get(self, url: str) -> str | None:
        row = self._conn.execute(
            "SELECT body FROM responses WHERE key = ?", (cache_key(url),)
        ).fetchone()
        return row[0] if row else None

    def put(self, url: str, body: str) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO responses (key, url, body, fetched_at) VALUES (?, ?, ?, ?)",
            (cache_key(url), url, body, datetime.now(timezone.utc).isoformat()),
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()


def default_fetch(url: str, timeout: float = 30.0) -> str:
    """Plain GET. urlopen raises HTTPError for non-2xx responses, so a non-200 never reaches the cache."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8")


def cached_get(url: str, cache: HttpCache, fetch: Fetcher = default_fetch) -> tuple[str, bool]:
    """Return (body, was_cache_hit). Calls `fetch` only on a miss; if it raises, nothing is stored."""
    body = cache.get(url)
    if body is not None:
        return body, True
    body = fetch(url)
    cache.put(url, body)
    return body, False
