"""Run the pipeline over a labelled set of citations and compare expected vs actual verdicts.

Live script, not a pytest test: it calls arXiv and Gemini (cached, throttled). The logic
below is tested offline in tests/test_eval.py with a fake `audit`.

    python -m citation_auditor.eval [--cases eval/cases.json] [--out eval/last_run.json]
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from functools import partial
from pathlib import Path
from typing import Callable

from pydantic import BaseModel

from citation_auditor.cache import HttpCache
from citation_auditor.models import AuditResult, Citation, Verdict
from citation_auditor.pipeline import audit

ERROR = "ERROR"  # the pipeline raised (rate limit, timeout, ...); not a verdict


class EvalCase(BaseModel):
    id: str
    claim: str
    citation: Citation
    expected: Verdict
    note: str = ""


class CaseResult(BaseModel):
    id: str
    expected: Verdict
    actual: str  # a Verdict value, or ERROR
    quote: str | None = None
    reason: str = ""

    @property
    def passed(self) -> bool:
        return self.actual == self.expected.value


AuditFn = Callable[[str, Citation], AuditResult]


def load_cases(path: str | Path) -> list[EvalCase]:
    return [EvalCase.model_validate(c) for c in json.loads(Path(path).read_text())]


def run_case(case: EvalCase, audit_fn: AuditFn) -> CaseResult:
    try:
        r = audit_fn(case.claim, case.citation)
    except Exception as e:  # one failing case (429, timeout) must not abort the batch
        return CaseResult(id=case.id, expected=case.expected, actual=ERROR, reason=f"{type(e).__name__}: {e}")
    return CaseResult(id=case.id, expected=case.expected, actual=r.verdict.value, quote=r.quote, reason=r.reason)


def summarize(results: list[CaseResult]) -> dict:
    """Errors are reported separately and excluded from accuracy, so rate limits don't read as wrong verdicts."""
    scored = [r for r in results if r.actual != ERROR]
    confusion: dict[str, Counter] = defaultdict(Counter)
    for r in scored:
        confusion[r.expected.value][r.actual] += 1
    return {
        "total": len(results),
        "errors": len(results) - len(scored),
        "scored": len(scored),
        "correct": sum(r.passed for r in scored),
        "accuracy": (sum(r.passed for r in scored) / len(scored)) if scored else None,
        "recall": {
            v: f"{confusion[v][v]}/{sum(confusion[v].values())}" for v in confusion
        },
        "confusion": {exp: dict(row) for exp, row in confusion.items()},
    }


def main() -> None:
    from dotenv import load_dotenv  # only entry points read .env; library code reads os.environ

    load_dotenv()
    ap = argparse.ArgumentParser(description="Evaluate the pipeline on a labelled citation set.")
    ap.add_argument("--cases", default="eval/cases.json")
    ap.add_argument("--out", default="eval/last_run.json")
    args = ap.parse_args()

    cases = load_cases(args.cases)
    cache = HttpCache()
    audit_fn = partial(audit, cache=cache)
    results = []
    for case in cases:
        res = run_case(case, audit_fn)
        results.append(res)
        mark = "ok  " if res.passed else ("ERR " if res.actual == ERROR else "FAIL")
        print(f"{mark} {case.id:<22} expected {case.expected.value:<14} got {res.actual}", flush=True)
        if not res.passed:
            print(f"       reason: {res.reason}" + (f"\n       quote:  {res.quote}" if res.quote else ""), flush=True)

    summary = summarize(results)
    print(f"\naccuracy {summary['correct']}/{summary['scored']}"
          + (f" ({summary['accuracy']:.0%})" if summary["accuracy"] is not None else "")
          + f", errors {summary['errors']}")
    print("recall by expected verdict:", summary["recall"])
    for exp, row in summary["confusion"].items():
        print(f"  {exp:<14} -> {row}")

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(
        json.dumps({"summary": summary, "results": [r.model_dump(mode="json") for r in results]}, indent=2)
    )
    cache.close()


if __name__ == "__main__":
    main()
