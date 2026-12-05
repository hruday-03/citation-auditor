from pathlib import Path

from citation_auditor.eval import ERROR, CaseResult, EvalCase, load_cases, run_case, summarize
from citation_auditor.models import AuditResult, Citation, Verdict

CASES_PATH = Path(__file__).parent.parent / "eval" / "cases.json"


def case(expected=Verdict.SUPPORTS):
    return EvalCase(id="c", claim="x", citation=Citation(title="T", authors=["A"], year=2020), expected=expected)


def test_cases_file_is_valid_and_covers_every_verdict():
    cases = load_cases(CASES_PATH)
    assert len(cases) >= 20
    assert len({c.id for c in cases}) == len(cases)
    assert {c.expected for c in cases} == set(Verdict)


def test_run_case_match_and_mismatch():
    ok = run_case(case(), lambda claim, cit: AuditResult(verdict=Verdict.SUPPORTS, reason="r", quote="q"))
    assert ok.passed and ok.quote == "q"
    bad = run_case(case(), lambda claim, cit: AuditResult(verdict=Verdict.MISREPRESENTS, reason="r"))
    assert not bad.passed and bad.actual == "MISREPRESENTS"


def test_run_case_records_exception_as_error():
    def boom(claim, cit):
        raise RuntimeError("HTTP 429")
    res = run_case(case(), boom)
    assert res.actual == ERROR and "429" in res.reason and not res.passed


def test_summarize_excludes_errors_from_accuracy():
    def r(expected, actual):
        return CaseResult(id="x", expected=expected, actual=actual)
    s = summarize([
        r(Verdict.SUPPORTS, "SUPPORTS"),
        r(Verdict.SUPPORTS, "MISREPRESENTS"),
        r(Verdict.NOT_FOUND, "NOT_FOUND"),
        r(Verdict.NOT_FOUND, ERROR),
    ])
    assert (s["total"], s["errors"], s["scored"], s["correct"]) == (4, 1, 3, 2)
    assert s["accuracy"] == 2 / 3
    assert s["recall"] == {"SUPPORTS": "1/2", "NOT_FOUND": "1/1"}
    assert s["confusion"]["SUPPORTS"] == {"SUPPORTS": 1, "MISREPRESENTS": 1}


def test_summarize_with_no_results():
    assert summarize([])["accuracy"] is None
