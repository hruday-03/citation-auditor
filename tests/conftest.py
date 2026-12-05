import urllib.request
from pathlib import Path

import pytest

from citation_auditor.cache import HttpCache

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def block_network(monkeypatch):
    """CLAUDE.md rule: tests never hit a live API. Any real request fails the test."""
    def refuse(*args, **kwargs):
        raise RuntimeError("Live network access attempted in a test")
    monkeypatch.setattr(urllib.request, "urlopen", refuse)


@pytest.fixture
def cache(tmp_path):
    c = HttpCache(tmp_path / "cache.sqlite")
    yield c
    c.close()


@pytest.fixture
def fixture_text():
    return lambda name: (FIXTURES / name).read_text()


class FakeFetch:
    """Fetcher stand-in: returns canned bodies (or raises) and counts calls."""
    def __init__(self, body=None, error=None):
        self.body, self.error, self.calls = body, error, 0

    def __call__(self, url):
        self.calls += 1
        if self.error:
            raise self.error
        return self.body


@pytest.fixture
def fake_fetch():
    return FakeFetch


class FakeLLM:
    """llm(prompt, schema) stand-in: returns a canned dict (or raises) and records prompts."""
    def __init__(self, reply=None, error=None):
        self.reply, self.error, self.prompts = reply, error, []

    def __call__(self, prompt, schema):
        self.prompts.append(prompt)
        if self.error:
            raise self.error
        return self.reply

    @property
    def calls(self):
        return len(self.prompts)


@pytest.fixture
def fake_llm():
    return FakeLLM
