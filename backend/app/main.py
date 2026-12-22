"""FastAPI application factory."""
from __future__ import annotations

import logging
from typing import Literal

from fastapi import Depends, FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.admin import AdminService
from app.ai.schemas import IdeasRequest, ImageRequest, SaveLinkRequest, TextRequest, VideoSearchRequest
from app.ai.service import AIService
from app.config import Settings, get_settings, load_dotenv
from app.container import build_services
from app.content import ContentRepository
from app.errors import AppError, Forbidden, NotFound, RateLimited, Unauthorized
from app.flows import ideas_flow, text_flow
from app.images import ImageService
from app.repositories import UserRecord, UserRepository, normalize_language
from app.usage import UsageService
from app.videos import VideoService
from app.security.rate_limit import RateLimiter
from app.security.session import issue_token, verify_token
from app.security.telegram_auth import verify_init_data

log = logging.getLogger("storyai")


class TelegramLoginIn(BaseModel):
    init_data: str = Field(min_length=1, max_length=4096)


class BanIn(BaseModel):
    banned: bool


class LanguageIn(BaseModel):
    language: Literal["uz", "ru", "en"]


def _client_ip(request: Request) -> str:
    # Railway sits behind a proxy; the proxy appends the real address,
    # so only the LAST hop of X-Forwarded-For cannot be spoofed by the client.
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[-1].strip() if fwd else (request.client.host if request.client else "unknown")


def create_app(
    settings: Settings | None = None,
    users: UserRepository | None = None,
    ai: AIService | None = None,
    usage: UsageService | None = None,
    content: ContentRepository | None = None,
    images: ImageService | None = None,
    videos: VideoService | None = None,
    admin: AdminService | None = None,
) -> FastAPI:
    if settings is None:
        load_dotenv()
        settings = get_settings()
    services = build_services(settings, users, ai, usage, content, images, videos, admin)
    users, ai, usage, content, images, videos, admin = (
        services.users, services.ai, services.usage, services.content, services.images, services.videos, services.admin)

    logging.basicConfig(level=settings.log_level)
    app = FastAPI(title="Story AI API", docs_url=None if settings.is_production else "/docs", redoc_url=None)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    api_limiter = RateLimiter(settings.rate_limit_per_minute)
    auth_limiter = RateLimiter(settings.auth_rate_limit_per_minute)

    # ---------------------------------------------------------- error handling
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        headers = {"Retry-After": str(exc.retry_after)} if isinstance(exc, RateLimited) else None
        return JSONResponse({"error": {"code": exc.code, "message": exc.message}}, exc.status_code, headers=headers)

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception):
        log.exception("unhandled error")  # details stay in server logs only
        return JSONResponse({"error": {"code": "internal_error", "message": "Something went wrong."}}, 500)

    # ------------------------------------------------------------- dependencies
    async def current_user(request: Request) -> UserRecord:
        header = request.headers.get("authorization", "")
        scheme, _, token = header.partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise Unauthorized()
        telegram_id = verify_token(token, settings.session_secret)
        user = await users.get_by_telegram_id(telegram_id)
        if user is None:
            raise Unauthorized()
        if user.is_banned:
            raise Forbidden("This account is suspended.")
        api_limiter.hit(f"user:{user.telegram_id}")
        return user

    async def admin_user(user: UserRecord = Depends(current_user)) -> UserRecord:
        # Admin rights come from server configuration only, never from the client or the token.
        if user.telegram_id not in settings.admin_telegram_ids:
            raise Forbidden()
        return user

    # ------------------------------------------------------------------ routes
    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.post("/auth/telegram")
    async def auth_telegram(body: TelegramLoginIn, request: Request):
        auth_limiter.hit(f"ip:{_client_ip(request)}")
        tg_user = verify_init_data(body.init_data, settings.telegram_bot_token, settings.init_data_max_age_seconds)
        user = await users.upsert_from_telegram(tg_user)
        if user.is_banned:
            raise Forbidden("This account is suspended.")
        token = issue_token(user.telegram_id, settings.session_secret, settings.session_ttl_seconds)
        return {"token": token, "expires_in": settings.session_ttl_seconds, "user": _public(user)}

    @app.get("/me")
    async def me(user: UserRecord = Depends(current_user)):
        return {**_public(user), "is_admin": user.telegram_id in settings.admin_telegram_ids}

    @app.post("/ideas")
    async def story_ideas(body: IdeasRequest, user: UserRecord = Depends(current_user)):
        return await ideas_flow(ai, usage, content, user, body)

    @app.post("/text")
    async def text_ai(body: TextRequest, user: UserRecord = Depends(current_user)):
        return await text_flow(ai, usage, content, user, body)

    @app.get("/usage")
    async def my_usage(user: UserRecord = Depends(current_user)):
        return await usage.snapshot(user.id)

    @app.get("/history")
    async def history(limit: int = Query(20, ge=1, le=50), offset: int = Query(0, ge=0), user: UserRecord = Depends(current_user)):
        return {"items": [i.public() for i in await content.list_texts(user.id, limit, offset)]}

    @app.delete("/history/{item_id}")
    async def delete_history_item(item_id: str, user: UserRecord = Depends(current_user)):
        # scoped by the caller's own id: someone else's item is simply "not found"
        if not await content.delete_text(user.id, item_id):
            raise NotFound()
        return {"deleted": True}

    @app.post("/images", status_code=202)
    async def create_image(body: ImageRequest, user: UserRecord = Depends(current_user)):
        return {"job_id": await images.submit(user.id, body), "status": "queued"}

    @app.get("/jobs/{job_id}")
    async def job_status(job_id: str, user: UserRecord = Depends(current_user)):
        return await images.status(user.id, job_id)

    @app.patch("/me/language")
    async def set_language(body: LanguageIn, user: UserRecord = Depends(current_user)):
        await users.set_language(user.telegram_id, body.language)
        return {"language": body.language}

    @app.post("/videos/search")
    async def video_search(body: VideoSearchRequest, user: UserRecord = Depends(current_user)):
        return await videos.search(user.id, body)

    @app.post("/videos/saved", status_code=201)
    async def save_video_link(body: SaveLinkRequest, user: UserRecord = Depends(current_user)):
        return await videos.save_link(user.id, body)

    @app.get("/videos/saved")
    async def list_video_links(limit: int = Query(20, ge=1, le=50), offset: int = Query(0, ge=0), user: UserRecord = Depends(current_user)):
        return await videos.list_links(user.id, limit, offset)

    @app.delete("/videos/saved/{link_id}")
    async def delete_video_link(link_id: str, user: UserRecord = Depends(current_user)):
        await videos.delete_link(user.id, link_id)
        return {"deleted": True}

    @app.get("/admin/ping")
    async def admin_ping(_: UserRecord = Depends(admin_user)):
        return {"ok": True}

    @app.get("/admin/stats")
    async def admin_stats(a: UserRecord = Depends(admin_user)):
        return await admin.stats(a.telegram_id)

    @app.get("/admin/failed-jobs")
    async def admin_failed_jobs(limit: int = Query(50, ge=1, le=200), a: UserRecord = Depends(admin_user)):
        return await admin.failed_jobs(a.telegram_id, limit)

    @app.post("/admin/users/{telegram_id}/ban")
    async def admin_ban(telegram_id: int, body: BanIn, a: UserRecord = Depends(admin_user)):
        return await admin.set_ban(a.telegram_id, telegram_id, body.banned)

    return app


def _public(user: UserRecord) -> dict:
    return {"id": user.id, "first_name": user.first_name, "username": user.username, "language": user.language_code}
