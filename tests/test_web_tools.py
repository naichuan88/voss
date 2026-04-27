# -*- coding: utf-8 -*-
"""Tests for built-in web search and fetch tools."""

from voss.config import clear_settings_cache
from voss.core.web_tools import clear_web_tool_cache, get_builtin_web_tools, web_fetch, web_search


class FakeSearchResponse:
    def raise_for_status(self):
        return None

    def json(self):
        return {
            "organic_results": [
                {
                    "title": "Result 1",
                    "link": "https://example.com/a",
                    "snippet": "Snippet 1",
                    "source": "example.com",
                }
            ]
        }


class FakeFetchResponse:
    headers = {"content-type": "text/html; charset=utf-8"}
    text = """
    <html>
      <head><title>Example Page</title><script>ignore()</script></head>
      <body><main>Hello <a href="/next">next</a></main></body>
    </html>
    """
    url = "https://example.com/index.html"

    def raise_for_status(self):
        return None


class FakeClient:
    calls = []

    def __init__(self, *args, **kwargs):
        self.kwargs = kwargs

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def get(self, url, params=None):
        self.calls.append((url, params))
        if params is not None:
            return FakeSearchResponse()
        return FakeFetchResponse()


def setup_function():
    FakeClient.calls = []
    clear_settings_cache()
    clear_web_tool_cache()


def test_web_search_uses_serpapi_and_cache(monkeypatch):
    monkeypatch.setenv("VOSS_SEARCH_API_KEY", "test-key")
    monkeypatch.setattr("voss.core.web_tools.httpx.Client", FakeClient)
    clear_settings_cache()

    first = web_search("漏洞公告", target="example.com", num=1)
    second = web_search("漏洞公告", target="example.com", num=1)

    assert first == second
    assert len(FakeClient.calls) == 1
    url, params = FakeClient.calls[0]
    assert url.endswith("/search.json")
    assert params["q"] == "漏洞公告 site:example.com"
    assert params["api_key"] == "test-key"
    assert first["results"][0]["link"] == "https://example.com/a"


def test_web_fetch_extracts_title_text_links_and_cache(monkeypatch):
    monkeypatch.setattr("voss.core.web_tools.httpx.Client", FakeClient)

    first = web_fetch("https://example.com/index.html")
    second = web_fetch("https://example.com/index.html")

    assert first == second
    assert len(FakeClient.calls) == 1
    assert first["title"] == "Example Page"
    assert "Hello" in first["text"]
    assert "ignore()" not in first["text"]
    assert first["links"] == ["https://example.com/next"]


def test_builtin_web_tools_are_exposed():
    tools = get_builtin_web_tools()
    names = {tool.name for tool in tools}

    assert names == {"web_search", "web_fetch"}
