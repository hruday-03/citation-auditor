from datetime import date

from citation_auditor.arxiv import Paper
from citation_auditor.metadata import compare_metadata, surname
from citation_auditor.models import Citation

PAPER = Paper(
    arxiv_id="1706.03762v7", title="Attention Is All You Need",
    authors=["Ashish Vaswani", "Noam Shazeer", "Niki Parmar"],
    abstract="x", published=date(2017, 6, 12), url="https://arxiv.org/abs/1706.03762v7",
)


def cite(authors=("Vaswani", "Shazeer"), year=2017):
    return Citation(title=PAPER.title, authors=list(authors), year=year)


def test_matching_citation_has_no_issues():
    assert compare_metadata(cite(), PAPER) == []


def test_surname_forms():
    assert surname("Vaswani, A.") == surname("Ashish Vaswani") == surname("VASWANI") == "vaswani"
    assert surname("José Müller") == "muller"


def test_year_off_by_one_is_tolerated_but_two_is_not():
    assert compare_metadata(cite(year=2018), PAPER) == []
    (issue,) = compare_metadata(cite(year=2019), PAPER)
    assert issue.startswith("year")


def test_wrong_first_author_is_flagged():
    (issue,) = compare_metadata(cite(authors=("Shazeer", "Vaswani")), PAPER)
    assert issue.startswith("first author")


def test_unknown_later_author_is_flagged():
    (issue,) = compare_metadata(cite(authors=("Vaswani", "Nobody")), PAPER)
    assert "Nobody" in issue
