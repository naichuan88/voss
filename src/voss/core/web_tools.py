# -*- coding: utf-8 -*-
"""Built-in web search and fetch tools for hader."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Optional
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup
from langchain_core.tools import BaseTool, StructuredTool

from voss.config import get_settings

SERPAPI_ENDPOINT = "https://serpapi.com/search.json"
DEFAULT_MAX_CHARS = 6000
MAX_FETCH_CHARS = 20000


@dataclass
class CacheEntry:
    expires_at: float
    value: Any


class TTLCache:
    """Small in-process TTL cache for repeated search/fetch requests."""

    def __init__(self) -> None:
        self._items: dict[tuple[Any, ...], CacheEntry] = {}

    def get(self, key: tuple[Any, ...]) -> Any:
        entry = self._items.get(key)
        if entry is None:
            return None
        if entry.expires_at <= time.monotonic():
            self._items.pop(key, None)
            return None
        return entry.value

    def set(self, key: tuple[Any, ...], value: Any, ttl_seconds: int) -> None:
        if ttl_seconds <= 0:
            return
        self._items[key] = CacheEntry(
            expires_at=time.monotonic() + ttl_seconds,
            value=value,
        )

    def clear(self) -> None:
        self._items.clear()


_search_cache = TTLCache()
_fetch_cache = TTLCache()


def clear_web_tool_cache() -> None:
    """Clear built-in web tool caches, mainly for tests."""
    _search_cache.clear()
    _fetch_cache.clear()


def web_search(query: str, target: Optional[str] = None, num: Optional[int] = None) -> dict[str, Any]:
    """
    Search the public web with SerpAPI.
    """
    settings = get_settings().search
    if settings.provider != "serpapi":
        raise RuntimeError(f"不支持的搜索后端: {settings.provider}")
    if not settings.api_key:
        raise RuntimeError("SerpAPI API Key 未配置，请设置 VOSS_SEARCH_API_KEY")

    limit = num or settings.num
    if limit < 1 or limit > 20:
        raise RuntimeError("搜索结果数量必须在 1 到 20 之间")

    normalized_query = query.strip()
    if not normalized_query:
        raise RuntimeError("搜索关键词不能为空")

    cache_key = (
        "serpapi",
        settings.engine,
        settings.hl,
        settings.gl,
        limit,
        normalized_query,
        target or "",
    )
    cached = _search_cache.get(cache_key)
    if cached is not None:
        return cached

    request_query = normalized_query
    if target:
        request_query = f"{normalized_query} site:{target}"

    params = {
        "engine": settings.engine,
        "q": request_query,
        "api_key": settings.api_key,
        "hl": settings.hl,
        "gl": settings.gl,
        "num": limit,
    }

    try:
        with httpx.Client(timeout=settings.timeout_seconds) as client:
            response = client.get(SERPAPI_ENDPOINT, params=params)
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(f"SerpAPI 请求失败，状态码: {exc.response.status_code}") from exc
    except (httpx.RequestError, ValueError) as exc:
        raise RuntimeError("SerpAPI 请求失败，请检查网络或响应格式") from exc

    if payload.get("error"):
        raise RuntimeError(f"SerpAPI 返回错误: {payload['error']}")

    results = []
    for item in payload.get("organic_results", [])[:limit]:
        results.append(
            {
                "title": item.get("title", ""),
                "link": item.get("link", ""),
                "snippet": item.get("snippet", ""),
                "source": item.get("source", ""),
            }
        )

    output = {
        "provider": "serpapi",
        "query": normalized_query,
        "target": target,
        "results": results,
    }
    _search_cache.set(cache_key, output, settings.cache_ttl_seconds)
    return output


def web_fetch(url: str, max_chars: int = DEFAULT_MAX_CHARS) -> dict[str, Any]:
    """
    Fetch a single HTTP(S) page and extract readable static text.
    """
    settings = get_settings().search
    normalized_url = url.strip()
    if not normalized_url:
        raise RuntimeError("URL 不能为空")
    if max_chars < 1 or max_chars > MAX_FETCH_CHARS:
        raise RuntimeError(f"max_chars 必须在 1 到 {MAX_FETCH_CHARS} 之间")

    cache_key = ("fetch", normalized_url, max_chars)
    cached = _fetch_cache.get(cache_key)
    if cached is not None:
        return cached

    headers = {
        "User-Agent": "VOSS/0.2 web_fetch (+https://github.com/naichuan88/voss)",
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.8",
    }

    try:
        with httpx.Client(
            timeout=settings.timeout_seconds,
            follow_redirects=True,
            headers=headers,
        ) as client:
            response = client.get(normalized_url)
            response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(f"网页抓取失败，状态码: {exc.response.status_code}") from exc
    except httpx.RequestError as exc:
        raise RuntimeError("网页抓取失败，请检查网络或 URL") from exc

    content_type = response.headers.get("content-type", "")
    if "html" not in content_type and "text/plain" not in content_type and content_type:
        raise RuntimeError(f"不支持的内容类型: {content_type.split(';', 1)[0]}")

    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    text = soup.get_text(" ", strip=True)
    links = []
    for anchor in soup.find_all("a", href=True):
        href = str(anchor.get("href", "")).strip()
        if href:
            links.append(urljoin(str(response.url), href))

    output = {
        "url": normalized_url,
        "final_url": str(response.url),
        "title": title,
        "text": text[:max_chars],
        "truncated": len(text) > max_chars,
        "links": links[:100],
    }
    _fetch_cache.set(cache_key, output, settings.cache_ttl_seconds)
    return output


def get_builtin_web_tools() -> list[BaseTool]:
    """Return the built-in hader web tools."""
    return [
        StructuredTool.from_function(
            func=web_search,
            name="web_search",
            description=(
                "Search the public web with SerpAPI. Inputs: query, optional target, "
                "optional num. Use target to constrain results with site:target."
            ),
        ),
        StructuredTool.from_function(
            func=web_fetch,
            name="web_fetch",
            description=(
                "Fetch one authorized HTTP(S) URL and extract title, readable text, "
                "and links. URL host must be the authorized target or a subdomain."
            ),
        ),
    ]
