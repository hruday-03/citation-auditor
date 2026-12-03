import pytest

from citation_auditor.cache import HttpCache, cache_key, cached_get, default_fetch

URL = "https://example.org/api?q=x&n=5"


def test_miss_fetches_and_stores(cache, fake_fetch):
    fetch = fake_fetch(body="<xml/>")
    body, hit = cached_get(URL, cache, fetch)
    assert (body, hit, fetch.calls) == ("<xml/>", False, 1)
    assert cache.get(URL) == "<xml/>"


def test_hit_does_not_fetch(cache, fake_fetch):
    cache.put(URL, "<cached/>")
    fetch = fake_fetch(error=AssertionError("should not fetch on a hit"))
    assert cached_get(URL, cache, fetch) == ("<cached/>", True)
    assert fetch.calls == 0


def test_failed_fetch_is_not_cached(cache, fake_fetch):
    with pytest.raises(TimeoutError):
        cached_get(URL, cache, fake_fetch(error=TimeoutError()))
    assert cache.get(URL) is None
    # The next call tries the network again and succeeds.
    assert cached_get(URL, cache, fake_fetch(body="ok")) == ("ok", False)


def test_persists_across_instances(tmp_path):
    path = tmp_path / "c.sqlite"
    first = HttpCache(path)
    first.put(URL, "body")
    first.close()
    assert HttpCache(path).get(URL) == "body"


def test_param_order_does_not_matter(cache):
    cache.put("https://example.org/api?a=1&b=2", "body")
    assert cache.get("https://example.org/api?b=2&a=1") == "body"
    assert cache_key("https://x.org/p?b=2&a=1") == cache_key("https://x.org/p?a=1&b=2")


def test_path_from_env_var(tmp_path, monkeypatch):
    monkeypatch.setenv("CITATION_CACHE_PATH", str(tmp_path / "sub" / "env.sqlite"))
    HttpCache().close()
    assert (tmp_path / "sub" / "env.sqlite").exists()


def test_network_guard_is_active():
    with pytest.raises(RuntimeError, match="Live network"):
        default_fetch(URL)
