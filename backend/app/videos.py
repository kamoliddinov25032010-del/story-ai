"""Video Finder: search with quota, search history, and saved links."""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Protocol

from app.ai.providers import ProviderError
from app.ai.schemas import SaveLinkRequest, VideoSearchRequest
from app.ai.search_providers import SearchProvider
from app.errors import AppError, NotFound, ServiceUnavailable
from app.usage import UsageService

log = logging.getLogger("storyai.videos")
MAX_SAVED_LINKS = 100  # per user; plan-based limits come with the subscription stage
ATTRIBUTION = "Results link to the original sources. Videos belong to their owners; Story AI does not host or download them."


class TooManySaved(AppError):
    status_code = 409
    code = "saved_limit"
    message = "You have reached the maximum number of saved links."


class VideoRepository(Protocol):
    async def add_search(self, user_id: str, query: str, provider: str, count: int) -> None: ...
    async def save_link(self, user_id: str, title: str, url: str, source: str) -> str: ...
    async def list_links(self, user_id: str, limit: int, offset: int) -> list[dict]: ...
    async def count_links(self, user_id: str) -> int: ...
    async def delete_link(self, user_id: str, link_id: str) -> bool: ...


class InMemoryVideoRepository:
    def __init__(self):
        self.searches: list[dict] = []
        self.links: list[dict] = []

    async def add_search(self, user_id, query, provider, count) -> None:
        self.searches.append({"user_id": user_id, "query": query, "provider": provider, "result_count": count})

    async def save_link(self, user_id, title, url, source) -> str:
        link = {"id": str(uuid.uuid4()), "user_id": user_id, "title": title, "url": url, "source": source,
                "created_at": datetime.now(timezone.utc).isoformat()}
        self.links.append(link)
        return link["id"]

    async def list_links(self, user_id, limit, offset) -> list[dict]:
        mine = [dict(l) for l in reversed(self.links) if l["user_id"] == user_id]
        return [{k: v for k, v in l.items() if k != "user_id"} for l in mine[offset : offset + limit]]

    async def count_links(self, user_id) -> int:
        return sum(1 for l in self.links if l["user_id"] == user_id)

    async def delete_link(self, user_id, link_id) -> bool:
        for i, l in enumerate(self.links):
            if l["id"] == link_id and l["user_id"] == user_id:
                del self.links[i]
                return True
        return False


class VideoService:
    def __init__(self, provider: SearchProvider | None, repo: VideoRepository, usage: UsageService, timeout_seconds: float = 15.0):
        self._provider, self._repo, self._usage, self._timeout = provider, repo, usage, timeout_seconds

    @property
    def configured(self) -> bool:
        return self._provider is not None

    async def search(self, user_id: str, req: VideoSearchRequest) -> dict:
        if self._provider is None:
            raise ServiceUnavailable("Video search is not configured.")
        await self._usage.consume(user_id, "video_search")
        try:
            results = await asyncio.wait_for(self._provider.search(req.query, req.max_results), self._timeout)
        except (ProviderError, asyncio.TimeoutError) as exc:
            log.warning("video search failed: %s", exc or "timeout")
            await self._usage.refund(user_id, "video_search")
            raise ServiceUnavailable("Video search is temporarily unavailable. Please try again.") from None
        except BaseException:
            await self._usage.refund(user_id, "video_search")
            raise
        try:
            await self._repo.add_search(user_id, req.query, self._provider.name, len(results))
        except Exception:
            log.exception("could not record search history")
        return {
            "results": [
                {"title": r.title, "source": r.source, "channel": r.channel, "url": r.url, "thumbnail": r.thumbnail,
                 "duration_seconds": r.duration_seconds, "description": r.description}
                for r in results
            ],
            "attribution": ATTRIBUTION,
        }

    async def save_link(self, user_id: str, req: SaveLinkRequest) -> dict:
        if await self._repo.count_links(user_id) >= MAX_SAVED_LINKS:
            raise TooManySaved()
        return {"id": await self._repo.save_link(user_id, req.title, req.url, req.source)}

    async def list_links(self, user_id: str, limit: int, offset: int) -> dict:
        return {"items": await self._repo.list_links(user_id, limit, offset)}

    async def delete_link(self, user_id: str, link_id: str) -> None:
        if not await self._repo.delete_link(user_id, link_id):
            raise NotFound()
