import pytest

from citation_auditor.models import Citation, Verdict
from citation_auditor.pipeline import audit

TITLE = "Attention Is All You Need"
CLAIM = "The Transformer relies entirely on attention, with no recurrence."
GOOD = Citation(title=TITLE, authors=["Vaswani", "Shazeer"], year=2017)


@pytest.fixture
def run(cache, fake_fetch, fake_llm, fixture_text):
    def _run(citation=GOOD, feed="arxiv_attention.xml", reply=None):
        llm = fake_llm(reply=reply or {"label": "SUPPORTS", "quote": "q", "reason": "r"})
        result = audit(CLAIM, citation, cache, fake_fetch(body=fixture_text(feed)), llm)
        return result, llm
    return _run


def test_supports(run):
    result, llm = run()
    assert (result.verdict, result.quote, result.reason) == (Verdict.SUPPORTS, "q", "r")
    assert result.paper.arxiv_id == "1706.03762v7" and llm.calls == 1


def test_misrepresents(run):
    result, _ = run(reply={"label": "MISREPRESENTS", "quote": "q", "reason": "r"})
    assert result.verdict == Verdict.MISREPRESENTS


def test_unverifiable(run):
    result, _ = run(reply={"label": "UNVERIFIABLE", "quote": "", "reason": "r"})
    assert result.verdict == Verdict.UNVERIFIABLE and result.quote is None


def test_not_found_skips_llm(run):
    result, llm = run(feed="arxiv_empty.xml")
    assert result.verdict == Verdict.NOT_FOUND and result.paper is None and llm.calls == 0


def test_metadata_error_skips_llm(run):
    bad = Citation(title=TITLE, authors=["Vaswani"], year=2010)
    result, llm = run(citation=bad)
    assert result.verdict == Verdict.METADATA_ERROR and llm.calls == 0
    assert result.metadata_issues and result.paper is not None


def test_llm_failure_degrades_to_unverifiable(cache, fake_fetch, fake_llm, fixture_text):
    llm = fake_llm(error=ValueError("garbage"))
    result = audit(CLAIM, GOOD, cache, fake_fetch(body=fixture_text("arxiv_attention.xml")), llm)
    assert result.verdict == Verdict.UNVERIFIABLE
