import asyncio

import pytest
from pydantic import ValidationError

from app.ai.providers import ProviderError
from app.ai.schemas import SaveLinkRequest, VideoSearchRequest
from app.ai.search_providers import CachedSearchProvider, VideoResult, YouTubeSearchProvider, parse_iso_duration
from app.errors import NotFound, QuotaExceeded, ServiceUnavailable
from app.usage import InMemoryPlanRepository, InMemoryUsageStore, UsageService
from app.videos import MAX_SAVED_LINKS, InMemoryVideoRepository, TooManySaved, VideoService


def run(c):
    return asyncio.run(c)


R = VideoResult("Mercedes W124", "YouTube", "Chan", "https://www.youtube.com/watch?v=abc", "https://i/x.jpg", 125, "desc")


class Prov:
    name = "yt"

    def __init__(self, replies):
        self.replies, self.calls = list(replies), 0

    async def search(self, q, n):
        self.calls += 1
        r = self.replies.pop(0)
        if isinstance(r, BaseException):
            raise r
        return r


def svc(provider, repo=None):
    usage = UsageService(InMemoryPlanRepository(), InMemoryUsageStore())
    return VideoService(provider, repo or InMemoryVideoRepository(), usage), usage


# --------------------------------------------------------------- validation
@pytest.mark.parametrize("url", ["http://a.com/x", "ftp://a.com/x", "javascript:alert(1)", "https://u:p@a.com/x", "https:///x", "not a url"])
def test_save_link_rejects_unsafe_urls(url):
    with pytest.raises(ValidationError):
        SaveLinkRequest(title="t", url=url, source="YouTube")


def test_search_request_bounds():
    for bad in ({"query": "a"}, {"query": "ok query", "max_results": 11}):
        with pytest.raises(ValidationError):
            VideoSearchRequest(**bad)


# ----------------------------------------------------------------- YouTube
def test_iso_duration():
    assert parse_iso_duration("PT1H2M3S") == 3723 and parse_iso_duration("PT45S") == 45
    assert parse_iso_duration("P0D") is None and parse_iso_duration(None) is None and parse_iso_duration("PT") is None


class Resp:
    def __init__(self, status, body):
        self.status_code, self._b = status, body

    def json(self):
        return self._b


class Client:
    def __init__(self, *resps, exc=None):
        self.resps, self.exc, self.urls = list(resps), exc, []

    async def get(self, url, params):
        self.urls.append((url, params))
        if self.exc:
            raise self.exc
        return self.resps.pop(0)


SEARCH = {"items": [
    {"id": {"videoId": "v1"}, "snippet": {"title": "W124 &amp; friends", "channelTitle": "Cars", "description": "x" * 300,
                                          "thumbnails": {"medium": {"url": "https://i.ytimg.com/1.jpg"}}}},
    {"id": {"kind": "channel"}, "snippet": {}},  # not a video: ignored
]}
DETAILS = {"items": [{"id": "v1", "contentDetails": {"duration": "PT3M10S"}}]}


def test_youtube_maps_results_with_attribution():
    c = Client(Resp(200, SEARCH), Resp(200, DETAILS))
    out = run(YouTubeSearchProvider("KEY", client=c).search("w124", 5))
    assert len(out) == 1
    r = out[0]
    assert r.title == "W124 & friends" and r.url == "https://www.youtube.com/watch?v=v1" and r.channel == "Cars"
    assert r.duration_seconds == 190 and r.source == "YouTube" and len(r.description) == 160


@pytest.mark.parametrize("c", [Client(Resp(403, {})), Client(Resp(200, {"items": [{"id": {"videoId": "v"}}]}), Resp(200, {})),
                               Client(exc=TimeoutError())])
def test_youtube_failures_never_leak_key(c):
    with pytest.raises(ProviderError) as e:
        run(YouTubeSearchProvider("KEY", client=c).search("q", 3))
    assert "KEY" not in str(e.value)


def test_cache_avoids_repeat_calls_and_expires():
    now = [0.0]
    p = Prov([[R], [R]])
    cp = CachedSearchProvider(p, ttl_seconds=60, clock=lambda: now[0])
    run(cp.search("Hello", 3)), run(cp.search(" hello ", 3))
    assert p.calls == 1
    now[0] = 61
    run(cp.search("hello", 3))
    assert p.calls == 2


# ------------------------------------------------------------------ service
def test_search_returns_links_with_attribution_and_records_history():
    repo = InMemoryVideoRepository()
    s, usage = svc(Prov([[R]]), repo)
    out = run(s.search("u1", VideoSearchRequest(query="w124 cinematic")))
    assert out["results"][0]["url"].startswith("https://www.youtube.com/") and "original sources" in out["attribution"]
    assert repo.searches[0]["query"] == "w124 cinematic"


def test_provider_failure_refunds_and_hides_details():
    s, usage = svc(Prov([ProviderError("quota key=SECRET")]))
    with pytest.raises(ServiceUnavailable) as e:
        run(s.search("u1", VideoSearchRequest(query="abc")))
    assert "SECRET" not in e.value.message
    assert run(usage.snapshot("u1"))["features"]["video_search"]["used"] == 0


def test_quota_blocks_before_provider():
    p = Prov([[R]] * 20)
    s, _ = svc(p)
    for _ in range(10):  # free daily limit
        run(s.search("u1", VideoSearchRequest(query="abc")))
    with pytest.raises(QuotaExceeded):
        run(s.search("u1", VideoSearchRequest(query="abc")))
    assert p.calls == 10


def test_not_configured():
    with pytest.raises(ServiceUnavailable):
        run(svc(None)[0].search("u1", VideoSearchRequest(query="abc")))


def test_saved_links_are_private_and_capped():
    s, _ = svc(Prov([]))
    link = SaveLinkRequest(title="t", url="https://www.youtube.com/watch?v=abc", source="YouTube")

    async def go():
        saved = await s.save_link("alice", link)
        assert (await s.list_links("bob", 10, 0))["items"] == []
        with pytest.raises(NotFound):
            await s.delete_link("bob", saved["id"])
        assert len((await s.list_links("alice", 10, 0))["items"]) == 1
        await s.delete_link("alice", saved["id"])
        for _ in range(MAX_SAVED_LINKS):
            await s.save_link("alice", link)
        with pytest.raises(TooManySaved):
            await s.save_link("alice", link)

    run(go())
