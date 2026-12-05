"""Fixed pipeline: resolve -> compare metadata -> judge -> verdict.

Code decides NOT_FOUND and METADATA_ERROR; the LLM only decides among
SUPPORTS / MISREPRESENTS / UNVERIFIABLE, and is only called if the first two
steps pass.
"""

from __future__ import annotations

import argparse
from functools import partial

from citation_auditor.arxiv import polite_fetch, search_by_title
from citation_auditor.cache import Fetcher, HttpCache
from citation_auditor.judge import LLM, judge
from citation_auditor.llm import generate_json
from citation_auditor.metadata import compare_metadata
from citation_auditor.models import AuditResult, Citation, Verdict


def audit(
    claim: str,
    citation: Citation,
    cache: HttpCache | None = None,
    fetch: Fetcher = polite_fetch,
    llm: LLM | None = None,
) -> AuditResult:
    cache = cache or HttpCache()
    llm = llm or partial(generate_json, cache=cache)

    paper = search_by_title(citation.title, cache, fetch)
    if paper is None:
        return AuditResult(verdict=Verdict.NOT_FOUND, reason="No arXiv paper with a matching title.")

    issues = compare_metadata(citation, paper)
    if issues:
        return AuditResult(
            verdict=Verdict.METADATA_ERROR,
            reason="Citation details do not match the paper.",
            paper=paper,
            metadata_issues=issues,
        )

    out = judge(claim, paper, llm)
    return AuditResult(verdict=Verdict(out.label), reason=out.reason, quote=out.quote or None, paper=paper)


if __name__ == "__main__":
    from dotenv import load_dotenv  # only the entry point reads .env; library code reads os.environ

    load_dotenv()
    ap = argparse.ArgumentParser(description="Audit one citation against one claim.")
    ap.add_argument("--claim", required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--author", action="append", default=[], help="repeatable, in citation order")
    ap.add_argument("--year", type=int, required=True)
    args = ap.parse_args()
    result = audit(args.claim, Citation(title=args.title, authors=args.author, year=args.year))
    print(result.model_dump_json(indent=2, exclude={"paper": {"abstract"}}))
