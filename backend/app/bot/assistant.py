"""The auto-reply assistant, independent of aiogram so it can be unit-tested."""
from __future__ import annotations

import asyncio
import logging
import re
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable

from app.bot.premium import COMMANDS as PREMIUM_COMMANDS, TONES, PremiumFeatures, in_work_hours, quick_answer
from app.bot.store import AssistantStore, Draft, Owner
from app.bot.texts import LANGUAGE_NAMES, MENU, PLAN_NAMES, menu_action, t
from app.config import Settings
from app.container import Services
from app.errors import QuotaExceeded
from app.repositories import UserRecord
from app.security.telegram_auth import TelegramUser

log = logging.getLogger("storyai.assistant")
INFO_MAX = {"free": 1500, "pro": 8000, "business": 8000}
MESSAGE_MAX = 1000
OWNER_PAUSE_SECONDS = 600  # the owner is talking themselves: stay out of the way
PREMIUM_DAYS = 30
MAX_DRAFTS = 500
CUSTOMER_HOURLY_LIMIT = 10  # AI replies per customer chat per hour: stops one spammer draining the owner's quota
CUSTOMER_WINDOW_SECONDS = 3600
REPLY_MAX_CHARS = 1000
IDLE_PRUNE_SECONDS = 24 * 3600
LINK = re.compile(r"(https?://|www\.|t\.me/|@\w{5,})", re.IGNORECASE)


@dataclass
class Out:
    """One thing to send. With `connection_id` it goes to a customer in the owner's name."""
    chat_id: int
    text: str
    buttons: list[list[tuple[str, str]]] = field(default_factory=list)
    menu: str = ""  # language of the main keyboard to attach
    connection_id: str = ""
    profile: tuple = ()  # ("name" | "bio" | "photo", value): edit the owner's profile first
    profile_connection: str = ""
    fail: str = ""  # sent instead of `text` if the profile edit fails


class Assistant(PremiumFeatures):
    def __init__(self, services: Services, settings: Settings, store: AssistantStore,
                 clock: Callable[[], float] = time.monotonic,
                 now: Callable[[], datetime] = lambda: datetime.now(timezone.utc)):
        self.now = now
        self._waiting_photo: set[int] = set()
        self.services, self.settings, self.store, self._clock = services, settings, store, clock
        self._waiting_info: set[int] = set()
        self._history: dict[tuple[int, int], deque] = defaultdict(lambda: deque(maxlen=6))
        self._latest: dict[tuple[int, int], int] = {}
        self._paused: dict[tuple[int, int], float] = {}
        self._notified: set[tuple[int, str]] = set()
        self._seen: dict[tuple[int, int], float] = {}  # last activity per customer chat, for pruning
        self._customer_hits: dict[tuple[int, int], deque] = defaultdict(deque)

    @property
    def _drafts(self) -> dict[str, Draft]:
        return self.store.drafts

    def save(self) -> None:
        self.services.save()
        self.store.save()

    # ------------------------------------------------------------ owner's own chat with the bot
    def on_text(self, user: UserRecord, text: str):
        return self._owner_command(user, (text or "").strip())

    async def _owner_command(self, user: UserRecord, text: str) -> list[Out]:
        lang, tg = user.language_code, user.telegram_id
        if user.is_banned:
            return [Out(tg, t(lang, "banned"))]
        owner = self.store.owner(tg)
        action = menu_action(text)
        arg = ""
        if text.startswith("/"):
            parts = text.split(maxsplit=1)
            arg = parts[1].strip() if len(parts) > 1 else ""
            action = text[1:].split()[0].split("@")[0].lower() if len(text) > 1 else "help"

        if not action:
            if tg not in self._waiting_info:
                return [Out(tg, t(lang, "use_menu"), menu=lang)]
            limit = INFO_MAX[await self.services.usage.plan_for(user.id)]
            if not 20 <= len(text) <= limit:
                return [Out(tg, t(lang, "info_length", limit=limit))]
            owner.info = text
            self._waiting_info.discard(tg)
            return [Out(tg, t(lang, "info_saved"), menu=lang)]

        self._waiting_info.discard(tg)
        self._waiting_photo.discard(tg)
        if action in PREMIUM_COMMANDS:
            return await self.premium_command(user, action, arg)
        if action == "tools":
            return [Out(tg, t(lang, "tools"), menu=lang)]
        if action == "info":
            self._waiting_info.add(tg)
            current = t(lang, "info_current", info=owner.info[:3000]) if owner.info else ""
            return [Out(tg, t(lang, "ask_info") + current)]
        if action == "mode":
            return [self._mode_menu(tg, lang, owner)]
        if action == "status":
            snap = await self.services.usage.snapshot(user.id)
            used = snap["features"]["reply"]
            return [Out(tg, t(lang, "status",
                              connected=t(lang, "yes" if owner.connection_id and owner.can_reply else "no"),
                              mode=t(lang, "mode_" + owner.mode), info=t(lang, "yes" if owner.info else "no"),
                              plan=PLAN_NAMES[snap["plan"]], used=used["used"], limit=used["limit"]), menu=lang)]
        if action == "premium":
            return [Out(tg, t(lang, "premium", stars=self.settings.premium_stars, days=PREMIUM_DAYS),
                        buttons=[[(t(lang, "buy", stars=self.settings.premium_stars), "buy")]])]
        if action == "language":
            return [Out(tg, t(lang, "language_prompt"),
                        buttons=[[(name, f"lang:{code}")] for code, name in LANGUAGE_NAMES.items()])]
        if action == "paysupport":
            contact = f"@{self.settings.support_username}" if self.settings.support_username else t(lang, "no_contact")
            return [Out(tg, t(lang, "paysupport", contact=contact))]
        if action == "start":
            return [Out(tg, t(lang, "welcome", name=user.first_name or ""), menu=lang)]
        return [Out(tg, t(lang, "help"), menu=lang)]

    def _mode_menu(self, tg: int, lang: str, owner: Owner) -> Out:
        buttons = [[(("✅ " if owner.mode == m else "") + t(lang, "mode_" + m), f"mode:{m}")] for m in ("draft", "auto", "off")]
        return Out(tg, t(lang, "mode_prompt"), buttons=buttons)

    async def on_button(self, user: UserRecord, data: str) -> list[Out]:
        lang, tg = user.language_code, user.telegram_id
        if user.is_banned:
            return []
        prefix, _, value = data.partition(":")
        owner = self.store.owner(tg)
        if prefix == "lang" and value in MENU:
            await self.services.users.set_language(tg, value)
            user.language_code = value
            return [Out(tg, t(value, "language_set"), menu=value)]
        if prefix == "mode" and value in ("draft", "auto", "off"):
            owner.mode = value
            return [Out(tg, t(lang, "mode_set", mode=t(lang, "mode_" + value)), menu=lang)]
        if prefix in ("ok", "no"):
            draft = self._drafts.get(value)
            if draft is None or draft.owner_id != tg:  # only the owner can send their own draft
                return [Out(tg, t(lang, "expired"))]
            del self._drafts[value]
            if prefix == "no":
                return [Out(tg, t(lang, "draft_dropped"))]
            if draft.connection_id != owner.connection_id or not owner.can_reply:
                return [Out(tg, t(lang, "not_connected"))]
            self._history[(tg, draft.chat_id)].append(("owner", draft.text))
            self.count_answer(owner)
            return [Out(draft.chat_id, draft.text, connection_id=draft.connection_id), Out(tg, t(lang, "draft_sent"))]
        if prefix in ("when", "tone"):
            if not await self.is_premium(user):
                return [Out(tg, t(lang, "premium_only"))]
            if prefix == "when" and value in ("", "inside", "outside") and owner.work_start >= 0:
                owner.reply_when = value
                return [Out(tg, t(lang, "saved"), menu=lang)]
            if prefix == "tone" and value in TONES:
                owner.tone = value
                return [Out(tg, t(lang, "saved"), menu=lang)]
        return [Out(tg, t(lang, "expired"))]

    # ------------------------------------------------------------ payments (Telegram Stars)
    async def grant_premium(self, user: UserRecord, charge_id: str) -> list[Out]:
        if charge_id not in self.store.payments:  # Telegram may deliver an update twice
            plans = self.services.usage._plans
            now = datetime.now(timezone.utc)
            current = await plans.get_active_subscription(user.id)
            start = max(now, current.expires_at) if current and current.expires_at else now
            plans.set(user.id, "pro", start + timedelta(days=PREMIUM_DAYS))
            self.store.payments.add(charge_id)
        return [Out(user.telegram_id, t(user.language_code, "premium_on", days=PREMIUM_DAYS), menu=user.language_code)]

    # ------------------------------------------------------------ business account
    async def on_connection(self, owner_tg: TelegramUser, connection_id: str, enabled: bool, can_reply: bool,
                            rights: tuple[str, ...] = ()) -> list[Out]:
        user = await self.services.users.upsert_from_telegram(owner_tg)
        owner = self.store.owner(owner_tg.id)
        if not enabled:
            if owner.connection_id == connection_id:
                owner.connection_id, owner.can_reply, owner.rights = "", False, []
            return [Out(owner_tg.id, t(user.language_code, "disconnected"))]
        owner.connection_id, owner.can_reply, owner.rights = connection_id, can_reply, list(rights)
        owner.bio_applied = ""
        key = "connected" if can_reply else "connected_no_rights"
        return [Out(owner_tg.id, t(user.language_code, key), menu=user.language_code)]

    async def on_customer_message(self, connection_id: str, chat_id: int, sender_id: int, sender_name: str,
                                  text: str, by_bot: bool = False, delay: float = 0.0) -> list[Out]:
        owner = self.store.by_connection(connection_id)
        if owner is None or by_bot:
            return []
        key = (owner.telegram_id, chat_id)
        text = (text or "").strip()[:MESSAGE_MAX]
        if sender_id == owner.telegram_id:  # the owner answered by hand
            self._paused[key] = self._clock() + OWNER_PAUSE_SECONDS
            self._latest[key] = self._latest.get(key, 0) + 1  # cancels a reply being prepared
            if text:
                self._history[key].append(("owner", text))
            return []
        if not text or owner.mode == "off" or not (owner.info or owner.quick) or not owner.can_reply:
            return []
        if self._paused.get(key, 0) > self._clock():
            return []
        self._seen[key] = self._clock()

        history = list(self._history[key])
        self._history[key].append(("customer", text))
        number = self._latest[key] = self._latest.get(key, 0) + 1
        if delay:
            await asyncio.sleep(delay)
        if self._latest[key] != number:  # a newer message will be answered instead
            return []

        user = await self.services.users.get_by_telegram_id(owner.telegram_id)
        if user is None or user.is_banned:
            return []
        lang = user.language_code
        premium = await self.is_premium(user)
        if premium and owner.reply_when and owner.work_start >= 0:
            if in_work_hours(owner, self.local_now()) != (owner.reply_when == "inside"):
                return []
        who = (sender_name or "?")[:60]
        ready = quick_answer(owner, text) if premium else ""
        if ready:  # written by the owner: no AI call, no quota
            return self._answer(owner, lang, connection_id, chat_id, who, text, ready)
        if not owner.info:
            return []
        if not self._customer_allowed(key):
            return []
        try:
            await self.services.usage.consume(user.id, "reply")
        except QuotaExceeded:
            return self._notify_once(owner.telegram_id, lang, "quota")
        try:
            result = (await self.services.ai.generate_reply(
                owner.info, history, text, owner.tone if premium else "normal")).data
        except Exception:
            await self.services.usage.refund(user.id, "reply")
            log.exception("reply failed owner=%s", owner.telegram_id)
            return self._notify_once(owner.telegram_id, lang, "ai_down")
        if self._latest[key] != number:
            return []

        reply = (result.reply or "").strip()
        if result.can_answer and reply and not self._reply_is_safe(reply, owner.info):
            log.warning("unsafe reply blocked owner=%s", owner.telegram_id)
            result = result.model_copy(update={"can_answer": False})
        if not result.can_answer or not result.reply:
            self.count_unanswered(owner, who, text)
            return [Out(owner.telegram_id, t(lang, "needs_you", who=who, message=text))]
        return self._answer(owner, lang, connection_id, chat_id, who, text, result.reply)

    def _customer_allowed(self, key: tuple[int, int]) -> bool:
        now = self._clock()
        hits = self._customer_hits[key]
        while hits and now - hits[0] > CUSTOMER_WINDOW_SECONDS:
            hits.popleft()
        if len(hits) >= CUSTOMER_HOURLY_LIMIT:
            return False
        hits.append(now)
        return True

    @staticmethod
    def _reply_is_safe(reply: str, info: str) -> bool:
        """Cheap checks on the model's output before it reaches a customer in auto mode."""
        if len(reply) > REPLY_MAX_CHARS:
            return False
        for link in LINK.findall(reply):  # links and handles are allowed only if the owner wrote them
            if link.lower() not in info.lower():
                return False
        return True

    def _answer(self, owner: Owner, lang: str, connection_id: str, chat_id: int, who: str, text: str,
                reply: str) -> list[Out]:
        if owner.mode == "auto":
            self._history[(owner.telegram_id, chat_id)].append(("owner", reply))
            self.count_answer(owner)
            return [Out(chat_id, reply, connection_id=connection_id)]
        draft_id = uuid.uuid4().hex[:16]
        if len(self._drafts) >= MAX_DRAFTS:
            del self._drafts[next(iter(self._drafts))]
        self._drafts[draft_id] = Draft(owner.telegram_id, connection_id, chat_id, reply)
        return [Out(owner.telegram_id, t(lang, "draft", who=who, message=text, reply=reply),
                    buttons=[[(t(lang, "send"), f"ok:{draft_id}"), (t(lang, "drop"), f"no:{draft_id}")]])]

    def _notify_once(self, tg: int, lang: str, key: str) -> list[Out]:
        mark = (tg, f"{key}:{datetime.now(timezone.utc):%Y-%m-%d}")
        if mark in self._notified:
            return []
        self._notified.add(mark)
        return [Out(tg, t(lang, key))]
