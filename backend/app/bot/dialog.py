"""Chat flows of the bot, independent of aiogram.

Every handler is an async generator of `Reply` objects, so the whole
conversation can be unit-tested without Telegram. `handlers.py` only converts
updates into calls here and `Reply` objects into Telegram messages.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import AsyncIterator, get_args

from pydantic import ValidationError

from app.ai.schemas import (AspectRatio, IdeaCategory, IdeasRequest, ImageRequest, ImageStyle, TextKind,
                            TextRequest, VideoSearchRequest, WritingStyle)
from app.bot.texts import (CATEGORY_NAMES, IMAGE_STYLE_NAMES, KIND_NAMES, LANGUAGE_NAMES, PLAN_NAMES, SLOGAN,
                           STYLE_NAMES, format_idea, format_usage, format_variants, format_videos, menu_action, t)
from app.config import Settings
from app.container import Services
from app.errors import AppError, QuotaExceeded, RateLimited, ServiceUnavailable
from app.flows import ideas_flow, text_flow
from app.repositories import UserRecord
from app.security.rate_limit import RateLimiter

log = logging.getLogger("storyai.bot")
HISTORY_SIZE = 8


@dataclass
class Reply:
    text: str = ""
    buttons: list[list[tuple[str, str]]] = field(default_factory=list)  # inline: (label, callback data)
    menu: bool = False  # attach the persistent main menu keyboard
    photo: bytes | None = None


def _grid(prefix: str, names: dict[str, str], per_row: int = 2) -> list[list[tuple[str, str]]]:
    items = [(label, f"{prefix}:{code}") for code, label in names.items()]
    return [items[i:i + per_row] for i in range(0, len(items), per_row)]


class Dialog:
    def __init__(self, services: Services, settings: Settings):
        self.services, self.settings = services, settings
        self._state: dict[int, dict] = {}
        self._busy: set[int] = set()
        self._limiter = RateLimiter(limit=30, window_seconds=60)

    # ----------------------------------------------------------------- entry points
    async def on_text(self, user: UserRecord, text: str) -> AsyncIterator[Reply]:
        if (blocked := self._blocked(user)):
            yield blocked
            return
        lang, text = user.language_code, (text or "").strip()
        action = menu_action(text)
        if text.startswith("/"):
            action = text[1:].split()[0].split("@")[0].lower() if len(text) > 1 else "menu"
        if action:
            self._state.pop(user.telegram_id, None)
            async for reply in self._command(user, action):
                yield reply
            return

        state = self._state.get(user.telegram_id)
        if not state or state.get("step") != "input":
            yield Reply(t(lang, "menu"), menu=True)
            return
        if not text:
            yield Reply(t(lang, "need_text"))
            return
        async for reply in self._generate(user, state, text):
            yield reply

    async def on_button(self, user: UserRecord, data: str) -> AsyncIterator[Reply]:
        if (blocked := self._blocked(user)):
            yield blocked
            return
        lang, tg = user.language_code, user.telegram_id
        prefix, _, value = data.partition(":")
        state = self._state.get(tg)

        if prefix == "lang" and value in LANGUAGE_NAMES:
            await self.services.users.set_language(tg, value)
            user.language_code = value
            yield Reply(t(value, "language_set"), menu=True)
        elif prefix == "cat" and value in get_args(IdeaCategory):
            self._state[tg] = {"flow": "ideas", "step": "input", "category": value}
            buttons = [] if value == "custom" else [[(t(lang, "skip"), "skip:topic")]]
            yield Reply(t(lang, "ask_idea_topic"), buttons=buttons)
        elif prefix == "skip" and state and state.get("flow") == "ideas" and state.get("category") != "custom":
            async for reply in self._generate(user, state, ""):
                yield reply
        elif prefix == "kind" and value in get_args(TextKind):
            self._state[tg] = {"flow": "text", "step": "style", "kind": value}
            yield Reply(t(lang, "ask_style"), buttons=_grid("style", STYLE_NAMES[lang]))
        elif prefix == "style" and value in get_args(WritingStyle) and state and state.get("flow") == "text":
            state.update(step="input", style=value)
            yield Reply(t(lang, "ask_text_topic"))
        elif prefix == "img" and value in get_args(ImageStyle):
            self._state[tg] = {"flow": "image", "step": "ratio", "style": value}
            yield Reply(t(lang, "ask_ratio"), buttons=[[(r, f"ratio:{r}") for r in get_args(AspectRatio)]])
        elif prefix == "ratio" and value in get_args(AspectRatio) and state and state.get("flow") == "image":
            state.update(step="input", ratio=value)
            yield Reply(t(lang, "ask_image_prompt"))
        elif prefix == "hist":
            yield await self._show_history_item(user, value)
        elif prefix == "del":
            deleted = await self.services.content.delete_text(user.id, value)
            yield Reply(t(lang, "deleted" if deleted else "not_found"))
        else:
            yield Reply(t(lang, "expired"), menu=True)

    # ----------------------------------------------------------------- commands
    async def _command(self, user: UserRecord, action: str) -> AsyncIterator[Reply]:
        lang, s = user.language_code, self.services
        if action == "start":
            yield Reply(t(lang, "welcome", name=user.first_name or "", slogan=SLOGAN[lang]), menu=True)
        elif action in ("menu", "create", "cancel"):
            yield Reply(t(lang, "cancelled" if action == "cancel" else "menu"), menu=True)
        elif action in ("ideas", "text"):
            if not s.ai.text_configured:
                yield Reply(t(lang, "not_configured"))
            elif action == "ideas":
                yield Reply(t(lang, "ask_category"), buttons=_grid("cat", CATEGORY_NAMES[lang]))
            else:
                yield Reply(t(lang, "ask_kind"), buttons=_grid("kind", KIND_NAMES[lang]))
        elif action == "image":
            if not s.images.configured:
                yield Reply(t(lang, "not_configured"))
            else:
                yield Reply(t(lang, "ask_image_style"), buttons=_grid("img", IMAGE_STYLE_NAMES[lang], 3))
        elif action == "video":
            if not s.videos.configured:
                yield Reply(t(lang, "not_configured"))
            else:
                self._state[user.telegram_id] = {"flow": "video", "step": "input"}
                yield Reply(t(lang, "ask_video"))
        elif action == "history":
            items = await s.content.list_texts(user.id, HISTORY_SIZE, 0)
            if not items:
                yield Reply(t(lang, "history_empty"))
            else:
                buttons = [[(self._history_label(i, lang), f"hist:{i.id}")] for i in items]
                yield Reply(t(lang, "history_header"), buttons=buttons)
        elif action == "premium":
            fmt = lambda n: f"{n:,}".replace(",", " ")
            yield Reply(t(lang, "premium", pro=fmt(self.settings.pro_price_uzs), business=fmt(self.settings.business_price_uzs)))
        elif action == "language":
            yield Reply(t(lang, "language_prompt"), buttons=[[(name, f"lang:{code}")] for code, name in LANGUAGE_NAMES.items()])
        elif action == "help":
            yield Reply(t(lang, "help"), menu=True)
        elif action == "settings":
            snap = await s.usage.snapshot(user.id)
            yield Reply(t(lang, "settings", language=LANGUAGE_NAMES[lang], plan=PLAN_NAMES.get(snap["plan"], snap["plan"]),
                          usage=format_usage(snap, lang)))
        else:
            yield Reply(t(lang, "menu"), menu=True)

    # ----------------------------------------------------------------- generation
    async def _generate(self, user: UserRecord, state: dict, text: str) -> AsyncIterator[Reply]:
        lang, tg, flow = user.language_code, user.telegram_id, state["flow"]
        if tg in self._busy:
            yield Reply(t(lang, "busy"))
            return
        try:
            request = self._build_request(state, lang, text)
        except ValidationError:
            yield Reply(t(lang, "bad_input"))  # state is kept: the user can just retype
            return

        self._busy.add(tg)
        self._state.pop(tg, None)
        try:
            yield Reply(t(lang, "working_image" if flow == "image" else "working"))
            s = self.services
            again = [[(t(lang, "again"), self._again_data(state))]]
            if flow == "ideas":
                result = await ideas_flow(s.ai, s.usage, s.content, user, request)
                for number, idea in enumerate(result["ideas"], 1):
                    yield Reply(format_idea(number, idea, lang))
                yield Reply(t(lang, "done"), buttons=again)
            elif flow == "text":
                result = await text_flow(s.ai, s.usage, s.content, user, request)
                for message in format_variants(result["variants"], result["hashtags"]):
                    yield Reply(message)
                yield Reply(t(lang, "done"), buttons=again)
            elif flow == "image":
                job_id = await s.images.submit(user.id, request)
                data, error = await s.images.wait(user.id, job_id)
                if data is None:
                    yield Reply(t(lang, "image_failed_" + error), buttons=again)
                else:
                    yield Reply(t(lang, "done"), photo=data, buttons=again)
            else:
                result = await s.videos.search(user.id, request)
                if not result["results"]:
                    yield Reply(t(lang, "no_videos"))
                else:
                    yield Reply(format_videos(result["results"], lang))
                self._state[tg] = {"flow": "video", "step": "input"}  # keep searching
        except AppError as exc:
            yield Reply(t(lang, self._error_key(exc)))
        except Exception:
            log.exception("generation failed flow=%s user=%s", flow, user.id)
            yield Reply(t(lang, "error"))
        finally:
            self._busy.discard(tg)

    @staticmethod
    def _build_request(state: dict, lang: str, text: str):
        flow = state["flow"]
        if flow == "ideas":
            return IdeasRequest(category=state["category"], topic=text, language=lang, count=5)
        if flow == "text":
            return TextRequest(kind=state["kind"], style=state["style"], topic=text, language=lang)
        if flow == "image":
            return ImageRequest(prompt=text, style=state["style"], aspect_ratio=state["ratio"])
        return VideoSearchRequest(query=text)

    @staticmethod
    def _again_data(state: dict) -> str:
        key = {"ideas": ("cat", "category"), "text": ("kind", "kind"), "image": ("img", "style")}.get(state["flow"])
        return f"{key[0]}:{state[key[1]]}" if key else "noop"

    # ----------------------------------------------------------------- helpers
    def _blocked(self, user: UserRecord) -> Reply | None:
        if user.is_banned:
            return Reply(t(user.language_code, "banned"))
        try:
            self._limiter.hit(f"tg:{user.telegram_id}")
        except RateLimited:
            return Reply(t(user.language_code, "slow_down"))
        return None

    @staticmethod
    def _error_key(exc: AppError) -> str:
        if isinstance(exc, QuotaExceeded):
            return "quota"
        if isinstance(exc, ServiceUnavailable):
            return "unavailable"
        return "error"

    @staticmethod
    def _history_label(item, lang: str) -> str:
        if item.kind == "ideas":
            title = CATEGORY_NAMES[lang].get(item.title, item.title)
            return f"💡 {title or ''}"[:40]
        return f"✍️ {item.title or KIND_NAMES[lang].get(item.kind, item.kind)}"[:40]

    async def _show_history_item(self, user: UserRecord, item_id: str) -> Reply:
        lang = user.language_code
        items = await self.services.content.list_texts(user.id, 50, 0)  # scoped to the caller
        item = next((i for i in items if i.id == item_id), None)
        if item is None:
            return Reply(t(lang, "not_found"))
        try:
            data = json.loads(item.body)
            if item.kind == "ideas":
                body = "\n\n".join(format_idea(n, idea, lang) for n, idea in enumerate(data, 1))
            else:
                body = "\n\n".join(format_variants(data["variants"], data["hashtags"]))
        except (ValueError, KeyError, TypeError):
            body = item.body
        return Reply(body, buttons=[[(t(lang, "delete"), f"del:{item.id}")]])
