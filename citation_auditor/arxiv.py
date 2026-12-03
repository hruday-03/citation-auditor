"""Look up an arXiv paper by title and return its metadata plus abstract.

Approach: search loosely, then match strictly. arXiv's title search
returns anything that contains the phrase. For "Attention Is All You Need" it
also returns "Not All Attention Is All You Need" and "Tensor Product Attention
Is All You Need". Taking the top hit would quietly attach the wrong paper to
a citation, which later shows up as a false METADATA_ERROR or MISREPRESENTS.
So we fetch a few candidates and accept one only if its title closely
matches. Otherwise we return None, which callers can map to NOT_FOUND.
"""

from __future__ import annotations

import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import date
from difflib import SequenceMatcher
from urllib.parse import urlencode

from pydantic import BaseModel

from citation_auditor.cache import Fetcher, HttpCache, cached_get, default_fetch

API_URL = "https://export.arxiv.org/api/query"
MAX_RESULTS = 5
MATCH_THRESHOLD = 0.9
MIN_SECONDS_BETWEEN_REQUESTS = 3.0  # arXiv API terms of use

NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


class Paper(BaseModel):
    arxiv_id: str
    title: str
    authors: list[str]
    abstract: str
    published: date
    doi: str | None = None
    journal_ref: str | None = None
    url: str


def normalize_title(title: str) -> str:
    """Lowercase, turn punctuation into spaces, collapse whitespace. Used for both the query and the match."""
    return " ".join(re.sub(r"[^\w\s]", " ", title.lower()).split())


def build_query_url(title: str) -> str:
    params = {"search_query": f'ti:"{normalize_title(title)}"', "max_results": MAX_RESULTS}
    return f"{API_URL}?{urlencode(params)}"


def parse_feed(xml_text: str) -> list[Paper]:
    root = ET.fromstring(xml_text)
    papers = []
    for entry in root.findall("atom:entry", NS):
        def text(path: str) -> str | None:
            el = entry.find(path, NS)
            return " ".join(el.text.split()) if el is not None and el.text else None

        abs_url = text("atom:id") or ""
        papers.append(
            Paper(
                arxiv_id=abs_url.rsplit("/abs/", 1)[-1],
                title=text("atom:title") or "",
                authors=[" ".join(n.text.split()) for n in entry.findall("atom:author/atom:name", NS)],
                abstract=text("atom:summary") or "",
                published=(text("atom:published") or "")[:10],
                doi=text("arxiv:doi"),
                journal_ref=text("arxiv:journal_ref"),
                url=abs_url.replace("http://", "https://", 1),
            )
        )
    return papers


def best_match(title: str, candidates: list[Paper]) -> Paper | None:
    target = normalize_title(title)
    scored = [(SequenceMatcher(None, target, normalize_title(p.title)).ratio(), p) for p in candidates]
    if not scored:
        return None
    score, paper = max(scored, key=lambda sp: sp[0])
    return paper if score >= MATCH_THRESHOLD else None


_last_live_request = 0.0


def polite_fetch(url: str) -> str:
    """default_fetch with a minimum gap between live requests. Only called on a cache miss."""
    global _last_live_request
    wait = MIN_SECONDS_BETWEEN_REQUESTS - (time.monotonic() - _last_live_request)
    if wait > 0:
        time.sleep(wait)
    try:
        return default_fetch(url)
    finally:
        _last_live_request = time.monotonic()


def search_by_title(
    title: str, cache: HttpCache | None = None, fetch: Fetcher = polite_fetch
) -> Paper | None:
    paper, _ = _search(title, cache or HttpCache(), fetch)
    return paper


def _search(title: str, cache: HttpCache, fetch: Fetcher) -> tuple[Paper | None, bool]:
    if not normalize_title(title):
        return None, False
    body, hit = cached_get(build_query_url(title), cache, fetch)
    return best_match(title, parse_feed(body)), hit


if __name__ == "__main__":
    query = " ".join(sys.argv[1:]) or "Attention Is All You Need"
    paper, hit = _search(query, HttpCache(), polite_fetch)
    print(f"cache: {'hit' if hit else 'miss'}")
    print(paper.model_dump_json(indent=2) if paper else "no matching paper found")
