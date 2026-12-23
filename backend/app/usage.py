"""Plan resolution and usage quotas.

Rules enforced here, always on the server:
  * A paid plan counts only while its subscription is active AND not expired;
    otherwise the user is treated as Free.
  * Quota is consumed BEFORE an expensive generation and refunded if the
    generation fails, so users are never charged for failures.
  * Consumption is recorded as -1. A refund removes that exact consumption
    record, so it stays correct even when it happens after the period changed.

Limits below mirror the seed rows in 0001_init.sql. They are starting values,
not market-tested numbers. Keep both in sync until limits are loaded from the DB.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable, Protocol

from app.errors import QuotaExceeded


@dataclass(frozen=True)
class Limit:
    period: str  # 'day' | 'month' | 'total'
    value: int


DEFAULT_LIMITS: dict[str, dict[str, Limit]] = {
    "free": {
        "chat": Limit("day", 5),
        "ideas": Limit("day", 5), "text": Limit("day", 10), "image": Limit("day", 3),
        "video_search": Limit("day", 10), "reply": Limit("day", 30), "reel": Limit("day", 0),
    },
    "pro": {
        "chat": Limit("day", 50),
        "ideas": Limit("day", 30), "text": Limit("day", 80), "image": Limit("day", 20),
        "video_search": Limit("day", 60), "reply": Limit("day", 500), "reel": Limit("day", 10),
    },
    "start": {
        "chat": Limit("day", 20),
        "ideas": Limit("day", 15), "text": Limit("day", 30), "image": Limit("day", 8),
        "video_search": Limit("day", 25), "reply": Limit("day", 150), "reel": Limit("day", 3),
    },
    "plus": {
        "chat": Limit("day", 50),
        "ideas": Limit("day", 30), "text": Limit("day", 80), "image": Limit("day", 20),
        "video_search": Limit("day", 60), "reply": Limit("day", 500), "reel": Limit("day", 10),
    },
    "business": {
        "chat": Limit("day", 150),
        "ideas": Limit("day", 100), "text": Limit("day", 300), "image": Limit("day", 80),
        "video_search": Limit("day", 200), "reply": Limit("day", 2000), "reel": Limit("day", 40),
    },
}


@dataclass(frozen=True)
class Subscription:
    plan: str
    expires_at: datetime | None


def period_start(period: str, now: datetime) -> datetime:
    if period == "day":
        return now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "month":
        return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return datetime(1970, 1, 1, tzinfo=timezone.utc)


class PlanRepository(Protocol):
    async def get_active_subscription(self, user_id: str) -> Subscription | None: ...


class UsageStore(Protocol):
    async def consume(self, user_id: str, feature: str, limit: int, since: datetime, now: datetime) -> bool:
        """Atomically record one use if used < limit. Return False when the limit is reached."""

    async def refund(self, user_id: str, feature: str, now: datetime) -> None:
        """Undo one consumption made earlier (the most recent one)."""

    async def used(self, user_id: str, feature: str, since: datetime) -> int: ...


# ------------------------------------------------------------ in-memory (tests / local dev)
class InMemoryPlanRepository:
    def __init__(self):
        self._subs: dict[str, Subscription] = {}

    def set(self, user_id: str, plan: str, expires_at: datetime | None) -> None:
        self._subs[user_id] = Subscription(plan, expires_at)

    async def get_active_subscription(self, user_id: str) -> Subscription | None:
        return self._subs.get(user_id)


class InMemoryUsageStore:
    def __init__(self):
        self._ledger: dict[tuple[str, str], list[tuple[datetime, int]]] = defaultdict(list)
        self._lock = asyncio.Lock()

    async def consume(self, user_id, feature, limit, since, now) -> bool:
        async with self._lock:
            if self._used(user_id, feature, since) >= limit:
                return False
            self._ledger[(user_id, feature)].append((now, -1))
            return True

    async def refund(self, user_id, feature, now) -> None:
        async with self._lock:
            rows = self._ledger[(user_id, feature)]
            for i in range(len(rows) - 1, -1, -1):  # undo the most recent consumption
                if rows[i][1] == -1:
                    del rows[i]
                    return

    def _used(self, user_id, feature, since) -> int:
        return sum(1 for ts, d in self._ledger[(user_id, feature)] if d == -1 and ts >= since)

    async def used(self, user_id, feature, since) -> int:
        return self._used(user_id, feature, since)


# --------------------------------------------------------------------------- service
class UsageService:
    def __init__(
        self,
        plans: PlanRepository,
        store: UsageStore,
        limits: dict[str, dict[str, Limit]] | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ):
        self._plans, self._store = plans, store
        self._limits = limits or DEFAULT_LIMITS
        self._clock = clock

    async def plan_for(self, user_id: str) -> str:
        sub = await self._plans.get_active_subscription(user_id)
        if sub and sub.plan in self._limits and sub.plan != "free":
            if sub.expires_at is not None and sub.expires_at > self._clock():
                return sub.plan
        return "free"

    async def consume(self, user_id: str, feature: str) -> None:
        plan = await self.plan_for(user_id)
        limit = self._limits[plan].get(feature)
        if limit is None or limit.value == 0:
            raise QuotaExceeded("This feature is available on a paid plan.")
        now = self._clock()
        if not await self._store.consume(user_id, feature, limit.value, period_start(limit.period, now), now):
            raise QuotaExceeded("You have reached today's limit for your plan. Try again tomorrow or upgrade.")

    async def refund(self, user_id: str, feature: str) -> None:
        await self._store.refund(user_id, feature, self._clock())

    async def subscription(self, user_id: str) -> Subscription | None:
        return await self._plans.get_active_subscription(user_id)

    async def set_plan(self, user_id: str, plan: str, expires_at: datetime | None) -> None:
        self._plans.set(user_id, plan, expires_at)

    async def snapshot(self, user_id: str) -> dict:
        plan = await self.plan_for(user_id)
        now = self._clock()
        features = {}
        for feature, limit in self._limits[plan].items():
            used = await self._store.used(user_id, feature, period_start(limit.period, now))
            features[feature] = {"used": used, "limit": limit.value, "period": limit.period}
        return {"plan": plan, "features": features}
