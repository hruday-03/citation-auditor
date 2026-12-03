from datetime import date

from citation_auditor.arxiv import build_query_url, normalize_title, parse_feed, search_by_title

TITLE = "Attention Is All You Need"


def test_parse_feed_fields(fixture_text):
    papers = parse_feed(fixture_text("arxiv_attention.xml"))
    assert len(papers) == 5
    p = papers[0]
    assert p.arxiv_id == "1706.03762v7"
    assert p.title == TITLE
    assert p.authors[0] == "Ashish Vaswani" and len(p.authors) == 8
    assert p.abstract.startswith("The dominant sequence transduction models")
    assert p.published == date(2017, 6, 12)
    assert p.doi is None
    assert p.url == "https://arxiv.org/abs/1706.03762v7"


def test_parse_doi_and_journal_ref():
    xml = """<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
      <entry><id>http://arxiv.org/abs/1234.5678v1</id><title>T</title><summary>S</summary>
      <published>2020-01-02T00:00:00Z</published><author><name>A B</name></author>
      <arxiv:doi>10.1000/xyz</arxiv:doi><arxiv:journal_ref>Nature 1 (2020)</arxiv:journal_ref></entry></feed>"""
    (p,) = parse_feed(xml)
    assert (p.doi, p.journal_ref) == ("10.1000/xyz", "Nature 1 (2020)")


def test_empty_feed(fixture_text):
    assert parse_feed(fixture_text("arxiv_empty.xml")) == []


def test_normalize_title():
    assert normalize_title("  Element-wise  Attention:\nIs ALL you need? ") == "element wise attention is all you need"


def test_query_url_uses_normalized_title():
    assert "ti%3A%22attention+is+all+you+need%22" in build_query_url("Attention: Is All You Need!")


def test_exact_title_match(cache, fake_fetch, fixture_text):
    paper = search_by_title(TITLE, cache, fake_fetch(body=fixture_text("arxiv_attention.xml")))
    assert paper.arxiv_id == "1706.03762v7"


def test_case_and_punctuation_insensitive(cache, fake_fetch, fixture_text):
    paper = search_by_title("attention is all you need.", cache, fake_fetch(body=fixture_text("arxiv_attention.xml")))
    assert paper.arxiv_id == "1706.03762v7"


def test_near_miss_titles_are_rejected(cache, fake_fetch, fixture_text):
    # The feed has "Not All Attention Is All You Need" etc., but nothing close to this title.
    body = fixture_text("arxiv_attention.xml")
    assert search_by_title("Attention Is All You Need for Graph Learning", cache, fake_fetch(body=body)) is None


def test_no_results_returns_none(cache, fake_fetch, fixture_text):
    assert search_by_title("zxqv nonexistent paper flurbo", cache, fake_fetch(body=fixture_text("arxiv_empty.xml"))) is None


def test_second_call_is_served_from_cache(cache, fake_fetch, fixture_text):
    fetch = fake_fetch(body=fixture_text("arxiv_attention.xml"))
    first = search_by_title(TITLE, cache, fetch)
    second = search_by_title(TITLE, cache, fetch)
    assert first == second and fetch.calls == 1


def test_blank_title_skips_fetch(cache, fake_fetch):
    fetch = fake_fetch(error=AssertionError("should not fetch"))
    assert search_by_title(" ?! ", cache, fetch) is None and fetch.calls == 0
