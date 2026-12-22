"""Admin operations. Every action is written to the audit log (admin_logs).

Authorization (is this caller an admin?) is decided in the HTTP layer from the
server-side ADMIN_TELEGRAM_IDS list; this module assumes the caller is allowed
and records who did what.
"""
from __future__ import annotations

import logging
from typing import Protocol

from app.errors import Forbidden, NotFound
from app.repositories import UserRepository

log = logging.getLogger("storyai.admin")


class AdminRepository(Protocol):
    async def stats(self) -> dict: ...
    async def failed_jobs(self, limit: int) -> list[dict]: ...
    async def log(self, admin_telegram_id: int, action: str, target_type: str | None, target_id: str | None, details: dict) -> None: ...


class InMemoryAdminRepository:
    """Dev/test only: derives what it can from the in-memory stores."""

    def __init__(self, users=None, image_repo=None):
        self._users, self._images = users, image_repo
        self.logs: list[dict] = []

    async def stats(self) -> dict:
        jobs = getattr(self._images, "jobs", {})
        by_status: dict[str, int] = {}
        for j in jobs.values():
            by_status[j["status"]] = by_status.get(j["status"], 0) + 1
        return {
            "total_users": len(getattr(self._users, "_by_tg", {})), "new_users_24h": 0, "new_users_7d": 0, "active_users_24h": 0,
            "jobs_by_status_7d": by_status,
            "ai_cost_micro_usd_30d": sum(j.get("cost_micro_usd", 0) for j in jobs.values()), "revenue_minor_30d": 0,
        }

    async def failed_jobs(self, limit) -> list[dict]:
        jobs = getattr(self._images, "jobs", {})
        return [{"id": j["id"], "kind": j["kind"], "provider": j.get("provider"), "error_code": j.get("error_code")}
                for j in jobs.values() if j["status"] == "failed"][:limit]

    async def log(self, admin_telegram_id, action, target_type, target_id, details) -> None:
        self.logs.append({"admin_telegram_id": admin_telegram_id, "action": action, "target_type": target_type,
                          "target_id": target_id, "details": details})


class AdminService:
    def __init__(self, repo: AdminRepository, users: UserRepository, admin_ids: frozenset[int]):
        self._repo, self._users, self._admin_ids = repo, users, admin_ids

    async def stats(self, admin_tg: int) -> dict:
        await self._repo.log(admin_tg, "view_stats", None, None, {})
        return await self._repo.stats()

    async def failed_jobs(self, admin_tg: int, limit: int = 50) -> dict:
        await self._repo.log(admin_tg, "view_failed_jobs", None, None, {"limit": limit})
        return {"items": await self._repo.failed_jobs(limit)}

    async def set_ban(self, admin_tg: int, target_tg: int, banned: bool) -> dict:
        if target_tg in self._admin_ids:
            raise Forbidden("Administrators cannot be banned.")
        if not await self._users.set_banned(target_tg, banned):
            raise NotFound("User not found.")
        await self._repo.log(admin_tg, "ban" if banned else "unban", "user", str(target_tg), {})
        return {"telegram_id": target_tg, "is_banned": banned}
