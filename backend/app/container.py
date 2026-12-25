"""Builds the bot's services in one place. Tests pass fakes in; the bot runs with persist=True."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable

from app.ai.factory import build_ai_service
from app.ai.service import AIService
from app.config import Settings
from app.local_store import LocalStore
from app.repositories import InMemoryUserRepository, UserRepository
from app.usage import InMemoryPlanRepository, InMemoryUsageStore, UsageService


@dataclass
class Services:
    users: UserRepository
    ai: AIService
    usage: UsageService
    save: Callable[[], None] = lambda: None
    flush: Callable[[], None] = lambda: None


def build_services(settings: Settings, users: UserRepository | None = None, ai: AIService | None = None,
                   persist: bool = False, db=None) -> Services:
    users = users or InMemoryUserRepository()
    ai = ai or build_ai_service(settings)
    # daily quotas reset at local midnight (Tashkent by default)
    tz = timezone(timedelta(hours=settings.usage_utc_offset_hours))
    plans, ledger = InMemoryPlanRepository(), InMemoryUsageStore()
    usage = UsageService(plans, ledger, clock=lambda: datetime.now(tz))
    services = Services(users, ai, usage)
    if persist and (db is not None or settings.data_file):
        store = LocalStore(settings.data_file, users, plans, ledger, db=db)
        store.load()
        services.save = store.save
        services.flush = store.flush
    return services
