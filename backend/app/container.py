"""Builds every service from settings, in one place.

Used by both the API (app.main) and the Telegram bot (app.bot.run) so they share
identical wiring. Anything passed in explicitly overrides the default, which is
how tests inject fakes. Without Supabase credentials, in-memory stores are used
(development only: data is lost on restart); production refuses to start that way.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable

from app.ai.factory import build_ai_service, build_image_provider, build_search_provider
from app.ai.service import AIService
from app.admin import AdminService, InMemoryAdminRepository
from app.config import Settings
from app.content import ContentRepository, InMemoryContentRepository
from app.local_store import LocalStore
from app.images import ImageService, InMemoryImageRepository, InMemoryImageStorage
from app.repositories import InMemoryUserRepository, SupabaseUserRepository, UserRepository
from app.supabase_repos import (SupabaseContentRepository, SupabaseImageRepository, SupabaseImageStorage,
                                SupabasePlanRepository, SupabaseUsageStore, SupabaseVideoRepository, SupabaseAdminRepository)
from app.usage import InMemoryPlanRepository, InMemoryUsageStore, UsageService
from app.videos import InMemoryVideoRepository, VideoService


@dataclass
class Services:
    users: UserRepository
    ai: AIService
    usage: UsageService
    content: ContentRepository
    images: ImageService
    videos: VideoService
    admin: AdminService
    save: Callable[[], None] = lambda: None
    flush: Callable[[], None] = lambda: None


def build_services(
    settings: Settings,
    users: UserRepository | None = None,
    ai: AIService | None = None,
    usage: UsageService | None = None,
    content: ContentRepository | None = None,
    images: ImageService | None = None,
    videos: VideoService | None = None,
    admin: AdminService | None = None,
    persist: bool = False,
) -> Services:
    has_db = bool(settings.supabase_url and settings.supabase_service_role_key)
    if settings.is_production and not has_db and not persist:
        raise RuntimeError("Supabase is not configured")
    sb = (settings.supabase_url, settings.supabase_service_role_key)

    users = users or (SupabaseUserRepository(*sb) if has_db else InMemoryUserRepository())
    ai = ai or build_ai_service(settings)
    # daily quotas reset at local midnight (Tashkent by default), not at 05:00
    tz = timezone(timedelta(hours=settings.usage_utc_offset_hours))
    clock = lambda: datetime.now(tz)
    plans, ledger = InMemoryPlanRepository(), InMemoryUsageStore()
    usage = usage or (UsageService(SupabasePlanRepository(*sb), SupabaseUsageStore(*sb), clock=clock) if has_db
                      else UsageService(plans, ledger, clock=clock))
    content = content or (SupabaseContentRepository(*sb) if has_db else InMemoryContentRepository())
    image_repo = SupabaseImageRepository(*sb) if has_db else InMemoryImageRepository()
    images = images or ImageService(
        build_image_provider(settings),
        image_repo,
        SupabaseImageStorage(*sb, settings.storage_bucket) if has_db else InMemoryImageStorage(),
        usage, timeout_seconds=settings.image_timeout_seconds,
    )
    videos = videos or VideoService(
        build_search_provider(settings), SupabaseVideoRepository(*sb) if has_db else InMemoryVideoRepository(), usage)
    admin = admin or AdminService(
        SupabaseAdminRepository(*sb) if has_db else InMemoryAdminRepository(users, image_repo), users, settings.admin_telegram_ids)
    services = Services(users, ai, usage, content, images, videos, admin)
    if persist and not has_db and settings.data_file:
        store = LocalStore(settings.data_file, users, plans, ledger, content)
        store.load()
        services.save = store.save
        services.flush = store.flush
    return services
