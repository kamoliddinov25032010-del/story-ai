"""Video search providers.

Story AI only ever returns links to the ORIGINAL source with attribution.
It never downloads, re-hosts or strips watermarks from third-party videos.
Stock-video providers (licensed content is preferred) can be added by
implementing SearchProvider; YouTube is the first adapter.
"""
from __future__ import annotations

import asyncio
import html
import re
import time
from dataclasses import dataclass
from typing import Any, Callable, Protocol

from app.ai.providers import ProviderError


@dataclass(frozen=True)
class VideoResult:
    title: str
    source: str  # e.g. "YouTube"
    channel: str
    url: str  # original watch URL
    thumbnail: str | None
    duration_seconds: int | None
    description: str  # short excerpt of the source's own description


class SearchProvider(Protocol):
    name: str

    async def search(self, query: str, max_results: int) -> list[VideoResult]: ...


_DURATION = re.compile(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$")


def parse_iso_duration(value: str | None) -> int | None:
    m = _DURATION.match(value or "")
    if not m or not any(m.groups()):
        return None
    h, mi, s = (int(g or 0) for g in m.groups())
    return h * 3600 + mi * 60 + s


class YouTubeSearchProvider:
    """YouTube Data API v3. search.list (100 quota units) + videos.list (1 unit) for durations.
    Tested only against a stubbed HTTP client, never the live API."""

    name = "youtube"
    BASE = "https://www.googleapis.com/youtube/v3"

    def __init__(self, api_key: str, timeout: float = 10.0, client: Any = None):
        self._key, self._timeout, self._client = api_key, timeout, client

    def _get_client(self):
        if self._client is None:
            import httpx

            self._client = httpx.AsyncClient(timeout=self._timeout)
        return self._client

    async def _get(self, path: str, params: dict) -> dict:
        try:
            resp = await self._get_client().get(f"{self.BASE}/{path}", params={**params, "key": self._key})
        except Exception as exc:  # never include the URL: it carries the API key
            raise ProviderError(f"youtube: request failed: {type(exc).__name__}") from exc
        if resp.status_code != 200:
            raise ProviderError(f"youtube: HTTP {resp.status_code}")
        try:
            return resp.json()
        except ValueError as exc:
            raise ProviderError("youtube: invalid JSON") from exc

    async def search(self, query: str, max_results: int) -> list[VideoResult]:
        data = await self._get("search", {"part": "snippet", "type": "video", "q": query,
                                          "maxResults": max_results, "safeSearch": "moderate"})
        try:
            items = [i for i in data.get("items", []) if i.get("id", {}).get("videoId")]
            ids = [i["id"]["videoId"] for i in items]
            durations: dict[str, int | None] = {}
            if ids:
                details = await self._get("videos", {"part": "contentDetails", "id": ",".join(ids)})
                durations = {d["id"]: parse_iso_duration(d.get("contentDetails", {}).get("duration")) for d in details.get("items", [])}
            out = []
            for i in items:
                sn = i["snippet"]
                thumbs = sn.get("thumbnails", {})
                thumb = (thumbs.get("medium") or thumbs.get("high") or thumbs.get("default") or {}).get("url")
                vid = i["id"]["videoId"]
                out.append(VideoResult(
                    title=html.unescape(sn.get("title", "")).strip()[:200],
                    source="YouTube",
                    channel=html.unescape(sn.get("channelTitle", "")).strip()[:100],
                    url=f"https://www.youtube.com/watch?v={vid}",
                    thumbnail=thumb if thumb and thumb.startswith("https://") else None,
                    duration_seconds=durations.get(vid),
                    description=html.unescape(sn.get("description", "")).strip()[:160],
                ))
            return out
        except (KeyError, TypeError, AttributeError) as exc:
            raise ProviderError("youtube: unexpected response shape") from exc


class CachedSearchProvider:
    """Short-lived cache so repeated identical searches do not burn API quota."""

    def __init__(self, inner: SearchProvider, ttl_seconds: float = 600, max_entries: int = 200,
                 clock: Callable[[], float] = time.monotonic):
        self._inner, self._ttl, self._max, self._clock = inner, ttl_seconds, max_entries, clock
        self._cache: dict[tuple[str, int], tuple[float, list[VideoResult]]] = {}
        self.name = inner.name

    async def search(self, query: str, max_results: int) -> list[VideoResult]:
        key, now = (query.strip().lower(), max_results), self._clock()
        hit = self._cache.get(key)
        if hit and now - hit[0] < self._ttl:
            return hit[1]
        results = await self._inner.search(query, max_results)
        if len(self._cache) >= self._max:
            self._cache.pop(min(self._cache, key=lambda k: self._cache[k][0]))
        self._cache[key] = (now, results)
        return results
