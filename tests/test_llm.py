import json

import pytest

from citation_auditor.llm import LLMConfigError, generate_json

SCHEMA = {"type": "object"}


def envelope(obj):
    return json.dumps({"candidates": [{"content": {"parts": [{"text": json.dumps(obj)}]}}]})


class FakePost:
    def __init__(self, body=None, error=None):
        self.body, self.error, self.calls, self.last = body, error, 0, None

    def __call__(self, url, headers, payload):
        self.calls += 1
        self.last = (url, headers, payload)
        if self.error:
            raise self.error
        return self.body


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "secret-key")
    monkeypatch.setenv("GEMINI_MODEL", "test-model")


def test_request_shape_and_parsed_result(cache):
    post = FakePost(envelope({"label": "SUPPORTS"}))
    assert generate_json("hi", SCHEMA, cache, post) == {"label": "SUPPORTS"}
    url, headers, payload = post.last
    assert "test-model:generateContent" in url and "secret-key" not in url
    assert headers["x-goog-api-key"] == "secret-key"
    assert payload["generationConfig"]["responseSchema"] == SCHEMA
    assert payload["contents"][0]["parts"][0]["text"] == "hi"


def test_second_identical_call_is_cached(cache):
    post = FakePost(envelope({"a": 1}))
    generate_json("hi", SCHEMA, cache, post)
    assert generate_json("hi", SCHEMA, cache, post) == {"a": 1}
    assert post.calls == 1


def test_different_prompt_is_a_different_cache_entry(cache):
    post = FakePost(envelope({"a": 1}))
    generate_json("one", SCHEMA, cache, post)
    generate_json("two", SCHEMA, cache, post)
    assert post.calls == 2


def test_missing_key_raises_without_calling(cache, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY")
    post = FakePost(envelope({}))
    with pytest.raises(LLMConfigError):
        generate_json("hi", SCHEMA, cache, post)
    assert post.calls == 0


def test_http_error_is_not_cached(cache):
    with pytest.raises(TimeoutError):
        generate_json("hi", SCHEMA, cache, FakePost(error=TimeoutError()))
    ok = FakePost(envelope({"a": 1}))
    assert generate_json("hi", SCHEMA, cache, ok) == {"a": 1} and ok.calls == 1


def test_malformed_response_is_not_cached(cache):
    with pytest.raises(ValueError):
        generate_json("hi", SCHEMA, cache, FakePost(json.dumps({"candidates": []})))
    ok = FakePost(envelope({"a": 1}))
    generate_json("hi", SCHEMA, cache, ok)
    assert ok.calls == 1


def test_polite_post_waits_between_live_calls(monkeypatch):
    from citation_auditor import llm

    clock = {"now": 100.0, "slept": []}
    monkeypatch.setattr(llm.time, "monotonic", lambda: clock["now"])
    monkeypatch.setattr(llm.time, "sleep", lambda s: (clock["slept"].append(s), clock.update(now=clock["now"] + s)))
    monkeypatch.setattr(llm, "default_post", lambda *a: "body")
    monkeypatch.setattr(llm, "_last_live_call", 0.0)
    monkeypatch.setenv("GEMINI_MIN_SECONDS", "6")

    llm.polite_post("u", {}, {})  # first call: long since the last one, no wait
    llm.polite_post("u", {}, {})  # immediately again: must wait the full gap
    assert clock["slept"] == [6.0]


def test_cache_hit_never_throttles(cache, monkeypatch):
    from citation_auditor import llm

    monkeypatch.setattr(llm.time, "sleep", lambda s: pytest.fail("slept on a cache hit"))
    generate_json("hi", SCHEMA, cache, FakePost(envelope({"a": 1})))
    assert generate_json("hi", SCHEMA, cache) == {"a": 1}  # default poster, but served from cache
