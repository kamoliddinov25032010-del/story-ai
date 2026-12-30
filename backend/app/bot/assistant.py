"""The auto-reply assistant, independent of aiogram so it can be unit-tested."""
from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections import defaultdict, deque
from pathlib import Path
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable

from app.ai.grounding import reply_problem
from app.ai.reply_check import clean_reply
from app.bot.agent import AgentFeatures
from app.bot.engagement import EngagementFeatures
from app.bot.fun import FunFeatures
from app.bot.extras import ADMIN_COMMANDS, FAQ_TOPICS, FEEDBACK_KEEP, FEEDBACK_MAX_CHARS, PAYMENT_LOG_KEEP, SETUP_STEPS
from app.bot.groups import GroupFeatures
from app.bot.moderation import ModerationFeatures
from app.bot.more import MoreFeatures
from app.bot import news, profiles
from app.bot.plans import SOLD, PlanFeatures
from app.bot.profile import ProfileFeatures
from app.bot.premium import (ANSWER_MAX, COMMANDS as PREMIUM_COMMANDS, QUICK_MAX, TONES, PremiumFeatures, in_work_hours,
                             quick_answer)
from app.bot.store import AssistantStore, Draft, Owner
from app.bot.ui import INFO_LIMITS, PREMIUM_PANELS, ButtonUI
from app.bot.ui_texts import SECTION_OF, SECTIONS
from app.bot.texts import LANGUAGE_NAMES, MENU, PLAN_NAMES, menu_action, t
from app.config import Settings, miniapp_url
from app.container import Services
from app.errors import QuotaExceeded
from app.repositories import UserRecord
from app.security.telegram_auth import TelegramUser

log = logging.getLogger("storyai.assistant")
INFO_MAX = INFO_LIMITS
MESSAGE_MAX = 1000
HISTORY_MAX = 10  # earlier messages of a chat that the AI sees
OWNER_PAUSE_SECONDS = 600  # the owner is talking themselves: stay out of the way
PREMIUM_DAYS = 30
MAX_DRAFTS = 500
MUTE_SECONDS = 24 * 3600  # "stay silent with this customer" from a draft
CONTACTS_MAX = 500  # per owner
QUESTIONS_MAX = 20
CUSTOMER_HOURLY_LIMIT = 10  # AI replies per customer chat per hour: stops one spammer draining the owner's quota
CUSTOMER_WINDOW_SECONDS = 3600
REPLY_MAX_CHARS = 1000
INTRO_VIDEO = Path(__file__).resolve().parent / "media" / "intro.mp4"  # made by backend/tools/make_intro_video.py
IDLE_PRUNE_SECONDS = 24 * 3600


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
    admin: bool = False  # show the admin button on the main keyboard
    reply_to: int = 0  # message answered in a group
    section: str = ""  # which layer of the keyboard to show, "" = categories
    broadcast: tuple = ()  # (chat ids, text); `text` then reports {sent}/{total}
    document: tuple = ()  # (file name, bytes), sent with `text` as the caption
    mod: tuple = ()  # group action: ("delete", id) | ("mute", user, minutes) | ("pin", id) | ("edit", id) | ("post",)
    actor: int = 0  # the group owner the action is done for
    video: str = ""  # path of a video file sent before `text` (the intro on /start)
    post: dict | None = None  # a news post to send; with `broadcast` it goes to all of those chats
    confirm: bool = False  # "sent" notice: dropped when the send before it failed


class Assistant(ProfileFeatures, ModerationFeatures, PlanFeatures, MoreFeatures, ButtonUI, GroupFeatures, PremiumFeatures,
                FunFeatures, EngagementFeatures, AgentFeatures):
    def __init__(self, services: Services, settings: Settings, store: AssistantStore,
                 clock: Callable[[], float] = time.monotonic,
                 now: Callable[[], datetime] = lambda: datetime.now(timezone.utc)):
        self.now = now
        self._broadcast: dict[int, str] = {}  # admin's text waiting for confirmation
        self._section: dict[int, str] = {}  # the keyboard layer each owner is in
        self._flood: dict = {}
        self.bot_username = ""  # set at startup, for the add-to-group link
        self.bot_id = 0  # set at startup, to recognise replies to the bot in groups
        self._pending: dict[int, tuple[str, str]] = {}  # value a button asked the owner to type
        self._waiting_photo: set[int] = set()
        self.services, self.settings, self.store, self._clock = services, settings, store, clock
        self._waiting_info: set[int] = set()
        self._history: dict[tuple[int, int], deque] = defaultdict(lambda: deque(maxlen=HISTORY_MAX))
        self._latest: dict[tuple[int, int], int] = {}
        self._paused: dict[tuple[int, int], float] = {}
        self._notified: set[tuple[int, str]] = set()
        self._seen: dict[tuple[int, int], float] = {}  # last activity per customer chat, for pruning
        self._customer_hits: dict[tuple[int, int], deque] = defaultdict(deque)
        for name, rows in self.store.histories.items():
            owner_id, chat_id = name.split(":", 1)
            self._history[(int(owner_id), int(chat_id))].extend(tuple(pair) for pair in rows)
        self._waiting_feedback: set[int] = set()
        self._waiting_faq: dict[int, str] = {}
        self.init_fun()
        self.init_agent()
        self._news_draft: dict[int, dict] = {}  # admin's post waiting for "publish"
        self._subscribed: dict[int, tuple] = {}  # people recently seen to have joined the required chats
        self._sub_warned: set = set()
        self._start_payload: dict[int, str] = {}  # "/start ref_..." held back until they subscribe

    @property
    def _drafts(self) -> dict[str, Draft]:
        return self.store.drafts

    def save(self) -> None:
        """Ordinary change: written at most every few seconds (see the scheduler for the rest)."""
        self.services.save()
        self.store.save()

    def send_draft(self, tg: int, draft_id: str) -> tuple[str, Out | None]:
        """Approve a draft from the Mini App: returns ("ok", the customer message) or an error status.

        The draft is kept when the business connection is not usable, so the owner can retry.
        """
        owner = self.store.owner(tg)
        draft = self._drafts.get(draft_id)
        if draft is None or draft.owner_id != tg:
            return "expired", None
        if draft.connection_id != owner.connection_id or not owner.can_reply:
            return "not_connected", None
        del self._drafts[draft_id]
        self._remember((tg, draft.chat_id), "owner", draft.text)
        self.count_answer(owner)
        return "ok", Out(draft.chat_id, draft.text, connection_id=draft.connection_id, actor=tg)

    def answer_question(self, tg: int, question_id: str, text: str) -> tuple[str, Out | None]:
        """The owner's own answer to a waiting question: ("ok", the message to send) or an error status.

        A group question has no business connection and is answered by the bot in that group.
        """
        owner = self.store.owner(tg)
        question = next((q for q in owner.questions if q.get("id") == question_id), None)
        if question is None:
            return "expired", None
        connection = question.get("connection_id", "")
        if connection and (connection != owner.connection_id or not owner.can_reply):
            return "not_connected", None
        owner.questions = [q for q in owner.questions if q.get("id") != question_id]
        if connection:  # a group is not a customer chat: keep it out of the customer history
            self._remember((tg, question["chat_id"]), "owner", text[:4000])
        self.count_answer(owner)
        return "ok", Out(question["chat_id"], text[:4000], connection_id=connection, actor=tg)

    def _remember_contact(self, owner: Owner, chat_id: int, who: str) -> None:
        """Names for the customer list. Re-inserted on every message, so the oldest is dropped first."""
        owner.contacts.pop(str(chat_id), None)
        owner.contacts[str(chat_id)] = {"name": who[:40], "at": self.now().timestamp()}
        while len(owner.contacts) > CONTACTS_MAX:
            del owner.contacts[next(iter(owner.contacts))]

    def erase_customer_data(self, tg: int) -> None:
        """Delete everything stored about this owner's customers. Settings and mutes stay."""
        owner = self.store.owner(tg)
        for table in (owner.contacts, owner.customer_notes, owner.open_chats, owner.gap_counts,
                      owner.gap_suggestions, owner.gap_alerted, owner.lead_alerted):
            table.clear()
        owner.questions, owner.unanswered = [], []
        for draft_id in [key for key, draft in self._drafts.items() if draft.owner_id == tg]:
            del self._drafts[draft_id]
        for name in [name for name in self.store.histories if name.startswith(f"{tg}:")]:
            del self.store.histories[name]
        for key in [key for key in self._history if key[0] == tg]:
            del self._history[key]
        for key in [key for key in self._latest if key[0] == tg]:
            self._latest[key] += 1  # a reply still being prepared is dropped
        self.flush()

    def flush(self) -> None:
        """Write everything now. Used for payments, plan changes and shutdown."""
        self.save()  # plan and payment changes do not mark the stores dirty on their own
        self.services.flush()
        self.store.flush()

    # ------------------------------------------------------------ owner's own chat with the bot
    async def on_text(self, user: UserRecord, text: str) -> list[Out]:
        return self._flag_admin(await self._owner_command(user, (text or "").strip()))

    def _flag_admin(self, outs: list[Out]) -> list[Out]:
        for out in outs:
            if out.menu:
                out.admin = out.chat_id in self.settings.admin_telegram_ids
                out.section = self._section.get(out.chat_id, "")
        return outs

    async def _owner_command(self, user: UserRecord, text: str) -> list[Out]:
        lang, tg = user.language_code, user.telegram_id
        if user.is_banned:
            return [Out(tg, t(lang, "banned"))]
        newcomer = tg not in self.store.owners
        owner = self.store.owner(tg)
        action = menu_action(text)
        arg = ""
        if text.startswith("/"):
            parts = text.split(maxsplit=1)
            arg = parts[1].strip() if len(parts) > 1 else ""
            action = text[1:].split()[0].split("@")[0].lower() if len(text) > 1 else "help"

        if not action:
            if tg in self._pending:
                return await self.pending_text(user, text)
            if owner.setup_step >= 0:
                return await self._setup_answer(user, owner, text)
            if tg in self._waiting_feedback:
                self._waiting_feedback.discard(tg)
                return self._feedback(user, text)
            if tg in self._waiting_faq:
                return await self._faq_save(user, owner, self._waiting_faq.pop(tg), text)
            if tg in self._chatting:
                return await self.chat_message(user, text)
            if tg in self._agent and tg not in self._waiting_info:
                return await self.agent_message(user, text)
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
        self._waiting_feedback.discard(tg)
        self._waiting_faq.pop(tg, None)
        if action not in ("chat", "reset"):  # /reset keeps the chat open, any other command leaves it
            self._chatting.discard(tg)
        if action != "agent":
            self._agent.discard(tg)
        self._agent_waiting.pop(tg, None)  # moving on withdraws an unanswered "shall I do this?"
        owner.setup_step = -1  # choosing another command leaves the setup wizard
        self._pending.pop(tg, None)
        if action in SECTIONS or action in ("back", "start"):
            self._section[tg] = action if action in SECTIONS else ""
        elif action in SECTION_OF:
            self._section[tg] = SECTION_OF[action]
        if action == "start" and arg and newcomer:
            self.arrived(tg, arg)
        if action == "invite":
            return self.invite_screen(tg, lang)
        if action in SECTIONS or action == "back":
            return [Out(tg, t(lang, "sec_" + action), menu=lang)]
        if action == "admin" and not arg and tg in self.settings.admin_telegram_ids:
            return self.admin_panel(tg, lang)
        if action in PREMIUM_PANELS and not arg:
            return await self.panel(user, action)
        if action == "test":
            return self._ask(tg, lang, "test", t(lang, "ask_test"))
        if action == "pause":
            return self.pause_panel(tg, lang)
        if action == "week":
            return [Out(tg, self.week_text(tg, lang))]
        if action == "digest":
            return [Out(tg, self.digest_text(owner, lang, self.local_now()))]
        if action == "templates":
            return self.template_menu(tg, lang)
        if action == "news":
            return news.show(self, tg, lang)
        if action == "agent":
            return self.agent_start(tg, lang)
        if action == "chat":
            return self.chat_start(tg, lang)
        if action == "exit":
            return [Out(tg, t(lang, "chat_off"), menu=lang)]
        if action == "reset":
            return self.chat_reset(tg, lang)
        if action == "quiz":
            return self.quiz_text(tg, lang)
        if action == "score":
            return self.score_text(tg, lang)
        if action == "kurs":
            return await self.rates_text(tg, lang)
        if action in ADMIN_COMMANDS:
            if tg not in self.settings.admin_telegram_ids:
                return [Out(tg, t(lang, "help"), menu=lang)]  # admin commands stay hidden from others
            return await self._admin(user, action, arg)
        if action == "setup":
            owner.setup_step, owner.setup_answers = 0, []
            return [Out(tg, t(lang, "setup_intro") + "\n\n" + t(lang, "setup_q0"), buttons=self._setup_buttons(lang))]
        if action == "guide":
            return self.guide_screen(tg, lang, "")
        if action == "feedback":
            self._waiting_feedback.add(tg)
            return [Out(tg, t(lang, "feedback_ask"))]
        if action == "faq":
            if not await self.is_premium(user):
                return self._buy(tg, lang)
            return [Out(tg, t(lang, "faq_intro"),
                        buttons=[[(t(lang, "faq_" + topic), f"faq:{topic}")] for topic in FAQ_TOPICS])]
        if action in PREMIUM_COMMANDS:
            return await self.premium_command(user, action, arg)
        if action == "tools":
            return [Out(tg, t(lang, "tools"), menu=lang)]
        if action == "questions":  # one tap from the main keyboard: the customers waiting for the owner
            return self.questions_panel(tg, lang, owner)
        if action == "biztype":  # business profile (soha); "profile" is the Pro name and bio panel
            return self.profile_panel(tg, lang, owner)
        if action == "greet":
            return self.greet_panel(tg, lang, owner)
        if action == "miniapp":  # normally a web-app button opens the app itself; a typed label gets a link instead
            url = miniapp_url()
            if not url:
                return [Out(tg, t(lang, "help"), menu=lang)]
            return [Out(tg, t(lang, "miniapp_open"), buttons=[[(MENU[lang]["miniapp"], url)]], menu=lang)]
        if action == "info":
            self._waiting_info.add(tg)
            current = t(lang, "info_current", info=owner.info[:3000]) if owner.info else ""
            clear = [[(t(lang, "b_append"), "add:")], [(t(lang, "b_clear_info"), "ci:ask")]] if owner.info else []
            return [Out(tg, t(lang, "ask_info") + current, buttons=clear)]
        if action == "mode":
            return [self._mode_menu(tg, lang, owner)]
        if action == "status":
            snap = await self.services.usage.snapshot(user.id)
            used = snap["features"]["reply"]
            return [Out(tg, t(lang, "status",
                              connected=t(lang, "yes" if owner.connection_id and owner.can_reply else "no"),
                              mode=t(lang, "mode_" + owner.mode), info=t(lang, "yes" if owner.info else "no"),
                              plan=PLAN_NAMES[snap["plan"]], used=used["used"], limit=used["limit"])
                        + await self.status_more(user, lang, snap),
                        buttons=self.status_buttons(owner, lang))]
        if action == "premium":
            return await self.plans_screen(user)
        if action == "language":
            return [Out(tg, t(lang, "language_prompt"),
                        buttons=[[(name, f"lang:{code}")] for code, name in LANGUAGE_NAMES.items()])]
        if action == "paysupport":
            contact = f"@{self.settings.support_username}" if self.settings.support_username else t(lang, "no_contact")
            return [Out(tg, t(lang, "paysupport", contact=contact))]
        if action == "start":  # the intro video comes first, then the welcome text with the main keyboard
            intro = [Out(tg, t(lang, "intro_caption"), video=str(INTRO_VIDEO))] if INTRO_VIDEO.is_file() else []
            return intro + [Out(tg, t(lang, "welcome", name=user.first_name or ""), menu=lang)]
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
        if prefix == "nw":
            return self._flag_admin(news.button(self, tg, lang, value))
        if prefix == "ag":  # the answer to "shall I do this?" from AI ga buyruq
            return self._flag_admin(await self.agent_button(user, value))
        handled = await self.ui_button(user, prefix, value)
        if handled is not None:
            return self._flag_admin(handled)
        if prefix == "lang" and value in MENU:
            await self.services.users.set_language(tg, value)
            user.language_code = value
            return self._flag_admin([Out(tg, t(value, "language_set"), menu=value)])
        if prefix == "mode" and value in ("draft", "auto", "off"):
            owner.mode = value
            return self._flag_admin([Out(tg, t(lang, "mode_set", mode=t(lang, "mode_" + value)), menu=lang)])
        if prefix in ("ed", "mu"):
            draft = self._drafts.get(value)
            if draft is None or draft.owner_id != tg:
                return [Out(tg, t(lang, "expired"))]
            if prefix == "ed":
                return self._ask(tg, lang, "edit_draft", t(lang, "ask_edit"), data=value)
            del self._drafts[value]  # the customer's question is not answered: the owner takes over this chat
            owner.muted_chats[str(draft.chat_id)] = self.now().timestamp() + MUTE_SECONDS
            return [Out(tg, t(lang, "muted_done", hours=MUTE_SECONDS // 3600), buttons=[
                [(t(lang, "b_unmute"), f"um:{draft.chat_id}")]], menu=lang)]
        if prefix == "mm":  # the reply-mode choice, one tap from the status screen
            return [self._mode_menu(tg, lang, owner)]
        if prefix == "um":
            owner.muted_chats.pop(value, None)
            return self.muted_panel(tg, lang, owner)
        if prefix == "mq":
            return self.muted_panel(tg, lang, owner)
        if prefix == "qs":
            return self.questions_panel(tg, lang, owner)
        if prefix == "aq":
            question = next((q for q in owner.questions if q["id"] == value), None)
            if question is None:
                return [Out(tg, t(lang, "expired"))]
            return self._ask(tg, lang, "answer_q", t(lang, "ask_answer_q", who=question["who"],
                                                       message=question["text"]), data=value)
        if prefix == "dq":
            owner.questions = [q for q in owner.questions if q["id"] != value]
            return self.questions_panel(tg, lang, owner)
        if prefix in ("ok", "no"):
            draft = self._drafts.get(value)
            if draft is None or draft.owner_id != tg:  # only the owner can send their own draft
                return [Out(tg, t(lang, "expired"))]
            del self._drafts[value]
            if prefix == "no":
                return [Out(tg, t(lang, "draft_dropped"))]
            if draft.connection_id != owner.connection_id or not owner.can_reply:
                return [Out(tg, t(lang, "not_connected"))]
            self._remember((tg, draft.chat_id), "owner", draft.text)
            self.count_answer(owner)
            return [Out(draft.chat_id, draft.text, connection_id=draft.connection_id), Out(tg, t(lang, "draft_sent"), confirm=True)]
        if prefix == "qz":
            return self._flag_admin(self.quiz_answer(user, value))
        if prefix == "faq" and value in FAQ_TOPICS:
            if not await self.is_premium(user):
                return [Out(tg, t(lang, "premium_only"))]
            self.reset_waiting(tg)
            self._waiting_faq[tg] = value
            return [Out(tg, t(lang, "faq_ask"), buttons=[[(t(lang, "b_cancel"), "x:")]])]
        if prefix in ("when", "tone"):
            if not await self.is_premium(user):
                return [Out(tg, t(lang, "premium_only"))]
            if prefix == "when" and value in ("", "inside", "outside") and owner.work_start >= 0:
                owner.reply_when = value
                return self._flag_admin([Out(tg, t(lang, "saved"), menu=lang)])
            if prefix == "tone" and value in TONES:
                owner.tone = value
                return self._flag_admin([Out(tg, t(lang, "saved"), menu=lang)])
        return [Out(tg, t(lang, "expired"))]

    # ------------------------------------------------------------ payments (Telegram Stars)
    async def grant_premium(self, user: UserRecord, charge_id: str, plan: str = "pro", stars: int = 0) -> list[Out]:
        outs = []
        if charge_id not in self.store.payments:  # Telegram may deliver an update twice
            self.store.payments.add(charge_id)
            self._log_payment(user.telegram_id, stars or self.price(plan), PREMIUM_DAYS, "stars", charge=charge_id)
            await self.activate(user, plan, PREMIUM_DAYS)
            outs = await self.reward_referrer(user.telegram_id)
        name = PLAN_NAMES[await self.services.usage.plan_for(user.id)]
        return self._flag_admin([Out(user.telegram_id, t(user.language_code, "plan_on", name=name, days=PREMIUM_DAYS),
                                     menu=user.language_code)]) + outs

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
        return self._flag_admin([Out(owner_tg.id, t(user.language_code, key), menu=user.language_code)])

    async def on_customer_message(self, connection_id: str, chat_id: int, sender_id: int, sender_name: str,
                                  text: str, by_bot: bool = False, delay: float = 0.0,
                                  kind: str = "text") -> list[Out]:
        """The owner's greeting for a new customer goes first, when the owner switched it on."""
        owner = self.store.by_connection(connection_id)
        first = (owner is not None and not by_bot and sender_id != owner.telegram_id
                 and str(chat_id) not in owner.contacts
                 and not self._history.get((owner.telegram_id, chat_id)))  # the owner may have written first
        outs = await self._customer_message(connection_id, chat_id, sender_id, sender_name, text, by_bot, delay, kind)
        if first and owner.greet_new and owner.mode != "off" and owner.can_reply \
                and str(chat_id) not in owner.muted_chats and profiles.greeting(owner) \
                and not self.is_paused(owner) and self._paused.get((owner.telegram_id, chat_id), 0) <= self._clock():
            user = await self.services.users.get_by_telegram_id(owner.telegram_id)
            if user is None or user.is_banned:
                return outs
            outs = [Out(chat_id, profiles.greeting(owner), connection_id=connection_id)] + outs
        return outs

    async def _customer_message(self, connection_id: str, chat_id: int, sender_id: int, sender_name: str,
                                text: str, by_bot: bool = False, delay: float = 0.0,
                                kind: str = "text") -> list[Out]:
        """Every customer message is read and kept in the chat history, even when no reply goes out.

        A message the bot does not answer goes to the owner's question list and the owner is told,
        so nothing is dropped silently. Only states the owner chose (bot off, owner took over, mute,
        work hours) stay quiet, and the message is still kept.
        """
        owner = self.store.by_connection(connection_id)
        if owner is None:
            log.error("customer message for an unknown business connection (kind=%s)", kind)
            return []
        if by_bot:
            return []
        key = (owner.telegram_id, chat_id)
        text = (text or "").strip()[:MESSAGE_MAX]
        if sender_id == owner.telegram_id:  # the owner answered by hand
            self._paused[key] = self._clock() + OWNER_PAUSE_SECONDS
            self._latest[key] = self._latest.get(key, 0) + 1  # cancels a reply being prepared
            self.note_owner_reply(owner, chat_id)
            if text:
                self._remember(key, "owner", text)
            return []
        who = (sender_name or "?")[:60]
        unreadable = not text  # voice note, sticker, photo without a caption: the AI cannot read it
        if unreadable:
            text = f"[{kind or 'media'}]"
        history = list(self._history[key])
        self._remember_contact(owner, chat_id, who)
        self._remember(key, "customer", text)
        self.note_customer_chat(owner, chat_id, who, text)
        user = await self.services.users.get_by_telegram_id(owner.telegram_id)
        if user is None or user.is_banned:
            return []
        lang = user.language_code
        if (owner.mode == "off" or self.is_paused(owner) or self._paused.get(key, 0) > self._clock()
                or self.live_mutes(owner).get(str(chat_id), 0)):
            return []  # the owner chose this state: kept in history, nothing sent
        self._seen[key] = self._clock()
        if not owner.can_reply:
            return self._needs_owner(owner, lang, connection_id, chat_id, who, text)
        if unreadable or not (owner.info or owner.quick):
            return self._needs_owner(owner, lang, connection_id, chat_id, who, text)

        number = self._latest[key] = self._latest.get(key, 0) + 1
        if delay:
            await asyncio.sleep(delay)
        if self._latest[key] != number:  # a newer message will be answered instead, with this one in its history
            return []

        premium = await self.is_premium(user)
        if premium and owner.reply_when and owner.work_start >= 0:
            if in_work_hours(owner, self.local_now()) != (owner.reply_when == "inside"):
                return []  # the owner asked for no replies at this time: kept in history
        who = (sender_name or "?")[:60]
        ready = quick_answer(owner, text) if premium else ""
        if ready:  # written by the owner: no AI call, no quota
            return self._answer(owner, lang, connection_id, chat_id, who, text, ready)
        if not owner.info:  # quick answers only, and this question is not among them
            return self._needs_owner(owner, lang, connection_id, chat_id, who, text)
        if not self._customer_allowed(key):  # hourly limit for this chat: no reply, but the owner sees the question
            self.count_unanswered(owner, who, text)
            self.add_question(owner, chat_id, connection_id, who, text)
            return []
        try:
            await self.services.usage.consume(user.id, "reply")
        except QuotaExceeded:
            return self._needs_owner(owner, lang, connection_id, chat_id, who, text) + \
                self._notify_once(owner.telegram_id, lang, "quota")
        try:
            result = (await self.services.ai.generate_reply(
                owner.info, history, text, owner.tone if premium else "normal", kind=profiles.kind_of(owner),
                now=f"{self.local_now():%A %Y-%m-%d %H:%M}")).data
        except Exception:
            await self.services.usage.refund(user.id, "reply")
            log.exception("reply failed owner=%s", owner.telegram_id)
            return self._needs_owner(owner, lang, connection_id, chat_id, who, text) + \
                self._notify_once(owner.telegram_id, lang, "ai_down")
        if self._latest[key] != number:  # a newer message arrived meanwhile: this answer is never sent
            await self.services.usage.refund(user.id, "reply")
            return []

        reply = self._clean(result.reply or "", text, owner.info) if result.can_answer else None
        if result.can_answer and reply is None:
            log.warning("unsafe reply blocked owner=%s", owner.telegram_id)
            result = result.model_copy(update={"can_answer": False})
        elif reply is not None:
            result = result.model_copy(update={"reply": reply})
        if not result.can_answer or not result.reply:
            return self._needs_owner(owner, lang, connection_id, chat_id, who, text)
        return self._answer(owner, lang, connection_id, chat_id, who, text, result.reply)

    def profile_panel(self, tg: int, lang: str, owner: Owner) -> list[Out]:
        current = profiles.title(owner.profile, lang) if owner.profile in profiles.PROFILES else t(lang, "profile_none")
        rows = [[(profiles.title(key, lang), f"sp:{key}")] for key in profiles.KEYS]
        return [Out(tg, t(lang, "biztype_panel", current=current), buttons=rows)]

    def profile_pick(self, tg: int, lang: str, key: str) -> list[Out]:
        owner = self.store.owner(tg)
        if not profiles.apply(owner, key):
            return [Out(tg, t(lang, "profile_unknown"), menu=lang)]
        return [Out(tg, t(lang, "profile_set", title=profiles.title(key, lang)), menu=lang)]

    def greet_panel(self, tg: int, lang: str, owner: Owner) -> list[Out]:
        state = t(lang, "on" if owner.greet_new else "off")
        button = t(lang, "greet_off" if owner.greet_new else "greet_on")
        return [Out(tg, t(lang, "greet_state", state=state), buttons=[[(button, "gt:1")]])]

    def greet_toggle(self, tg: int, lang: str) -> list[Out]:
        owner = self.store.owner(tg)
        owner.greet_new = not owner.greet_new
        owner.greet_lang = lang if lang in ("uz", "ru", "en") else "uz"
        return [Out(tg, t(lang, "greet_on_ok" if owner.greet_new else "greet_off_ok"), menu=lang)]

    def _needs_owner(self, owner: Owner, lang: str, connection_id: str, chat_id: int, who: str,
                     text: str) -> list[Out]:
        """The bot leaves this customer to the owner: counted as unanswered, queued, and the owner is told."""
        self.count_unanswered(owner, who, text)
        qid = self.add_question(owner, chat_id, connection_id, who, text)
        return [Out(owner.telegram_id, t(lang, "needs_you", who=who, message=text),
                    buttons=[[(t(lang, "b_answer"), f"aq:{qid}")]])]

    def _remember(self, key: tuple[int, int], role: str, text: str) -> None:
        """Last messages of a customer chat, kept in the store so they survive a restart."""
        self._history[key].append((role, text))
        if role == "owner":  # answered (by hand, by the bot or from a draft): nobody is waiting here any more
            self.note_owner_reply(self.store.owner(key[0]), key[1])
        self.store.histories[f"{key[0]}:{key[1]}"] = [list(pair) for pair in self._history[key]]
        self.store.save()

    def _customer_allowed(self, key: tuple[int, int]) -> bool:
        now = self._clock()
        hits = self._customer_hits[key]
        while hits and now - hits[0] > CUSTOMER_WINDOW_SECONDS:
            hits.popleft()
        if len(hits) >= CUSTOMER_HOURLY_LIMIT:
            return False
        hits.append(now)
        return True

    @classmethod
    def _reply_is_safe(cls, reply: str, info: str, message: str = "") -> bool:
        return cls._clean(reply, message, info) is not None

    @staticmethod
    def _clean(reply: str, message: str, info: str) -> str | None:
        """The model's reply ready to send, or None (see app/ai/reply_check.py and app/ai/grounding.py)."""
        cleaned = clean_reply(reply.strip(), message, info, reply_problem)
        if cleaned is None:
            log.info("reply withheld by the reply check")
        return cleaned

    def _answer(self, owner: Owner, lang: str, connection_id: str, chat_id: int, who: str, text: str,
                reply: str) -> list[Out]:
        if owner.mode == "auto":
            self._remember((owner.telegram_id, chat_id), "owner", reply)
            self.count_answer(owner)
            return [Out(chat_id, reply, connection_id=connection_id)]
        draft_id = uuid.uuid4().hex[:16]
        if len(self._drafts) >= MAX_DRAFTS:
            del self._drafts[next(iter(self._drafts))]
        self._drafts[draft_id] = Draft(owner.telegram_id, connection_id, chat_id, reply, who, text)
        return [Out(owner.telegram_id, t(lang, "draft", who=who, message=text, reply=reply),
                    buttons=self.draft_buttons(lang, draft_id))]

    @staticmethod
    def draft_buttons(lang: str, draft_id: str) -> list:
        return [[(t(lang, "send"), f"ok:{draft_id}"), (t(lang, "drop"), f"no:{draft_id}")],
                [(t(lang, "b_edit"), f"ed:{draft_id}"), (t(lang, "b_mute_chat"), f"mu:{draft_id}")]]

    def add_question(self, owner: Owner, chat_id: int, connection_id: str, who: str, text: str) -> str:
        """A customer question the bot could not answer: kept until the owner replies or dismisses it."""
        qid = uuid.uuid4().hex[:8]
        owner.questions = (owner.questions + [{"id": qid, "chat_id": chat_id, "connection_id": connection_id,
                                               "who": who[:40], "text": text[:300]}])[-QUESTIONS_MAX:]
        return qid

    async def status_more(self, user: UserRecord, lang: str, snap: dict) -> str:
        """The other daily limits, and how long a paid plan still runs."""
        chat, agent = snap["features"]["chat"], snap["features"]["agent"]
        text = "\n" + t(lang, "status_limits", chat=chat["used"], chat_limit=chat["limit"],
                        agent=agent["used"], agent_limit=agent["limit"])
        sub = await self.services.usage.subscription(user.id)
        if snap["plan"] != "free" and sub and sub.expires_at:
            until = sub.expires_at.astimezone(self.local_now().tzinfo)
            days = max(0, -int((self.now() - sub.expires_at).total_seconds() // 86400))
            text += "\n" + t(lang, "status_until", date=f"{until:%d.%m.%Y}", days=days)
        return text

    def status_buttons(self, owner: Owner, lang: str) -> list:
        rows = [[(t(lang, "b_mode"), "mm:"), (t(lang, "b_pause_quick"), "pz:1")]]
        if owner.questions:
            rows.append([(t(lang, "b_questions", count=len(owner.questions)), "qs:")])
        muted = self.live_mutes(owner)
        if muted:
            rows.append([(t(lang, "b_muted", count=len(muted)), "mq:")])
        rows.append([(t(lang, "b_privacy"), "pv:")])
        return rows

    def live_mutes(self, owner: Owner) -> dict[str, float]:
        now = self.now().timestamp()
        return {chat: until for chat, until in owner.muted_chats.items() if until > now}

    def questions_panel(self, tg: int, lang: str, owner: Owner) -> list:
        if not owner.questions:
            return [Out(tg, t(lang, "questions_empty"), menu=lang)]
        rows = [[(f"{q['who']}: {q['text'][:30]}", f"aq:{q['id']}"), ("🗑", f"dq:{q['id']}")] for q in owner.questions]
        return [Out(tg, t(lang, "questions_panel"), buttons=rows)]

    def muted_panel(self, tg: int, lang: str, owner: Owner) -> list:
        muted = self.live_mutes(owner)
        if not muted:
            return [Out(tg, t(lang, "muted_empty"), menu=lang)]
        rows = [[(f"💬 {chat}", f"um:{chat}")] for chat in muted]
        return [Out(tg, t(lang, "muted_panel"), buttons=rows)]

    # ------------------------------------------------------------ setup wizard, FAQ, feedback
    @staticmethod
    def _setup_buttons(lang: str) -> list:
        return [[(t(lang, "b_skip"), "skip:"), (t(lang, "b_cancel"), "x:")]]

    async def _setup_answer(self, user: UserRecord, owner: Owner, text: str) -> list[Out]:
        lang, tg = user.language_code, user.telegram_id
        if not text:
            return [Out(tg, t(lang, "setup_empty"))]
        skip = text.strip().lower() in ("-", "yo'q", "yoq", "нет", "no")
        owner.setup_answers.append("" if skip else text[:500])
        owner.setup_step += 1
        if owner.setup_step < SETUP_STEPS:
            return [Out(tg, t(lang, f"setup_q{owner.setup_step}"), buttons=self._setup_buttons(lang))]
        lines = [t(lang, f"setup_l{i}") + ": " + answer for i, answer in enumerate(owner.setup_answers) if answer]
        owner.setup_step, owner.setup_answers = -1, []
        if lines:  # all skipped: keep whatever the owner had before
            limit = INFO_MAX[await self.services.usage.plan_for(user.id)]
            owner.info = "\n".join(lines)[:limit]
        return [Out(tg, t(lang, "setup_done"), menu=lang)]

    async def _faq_save(self, user: UserRecord, owner: Owner, topic: str, text: str) -> list[Out]:
        lang, tg = user.language_code, user.telegram_id
        if not text.strip():
            self._waiting_faq[tg] = topic
            return [Out(tg, t(lang, "faq_ask"))]
        answer = text.strip()[:ANSWER_MAX]
        words = FAQ_TOPICS[topic]
        new_words = [w for w in words if w not in owner.quick]
        if len(owner.quick) + len(new_words) > QUICK_MAX:
            return [Out(tg, t(lang, "faq_full", limit=QUICK_MAX), menu=lang)]
        for word in words:
            owner.quick[word] = answer
        return [Out(tg, t(lang, "faq_saved"), menu=lang)]

    def _feedback(self, user: UserRecord, text: str) -> list[Out]:
        lang, tg = user.language_code, user.telegram_id
        if not text.strip():
            self._waiting_feedback.add(tg)
            return [Out(tg, t(lang, "feedback_ask"))]
        if len(text) > FEEDBACK_MAX_CHARS:
            self._waiting_feedback.add(tg)
            return [Out(tg, t(lang, "feedback_long"))]
        self.store.feedback.append({"telegram_id": tg, "name": (user.first_name or "")[:60],
                                    "text": text.strip(), "at": datetime.now(timezone.utc).isoformat()})
        del self.store.feedback[:-FEEDBACK_KEEP]
        return [Out(tg, t(lang, "feedback_thanks"), menu=lang)]

    def _log_payment(self, telegram_id: int, stars: int, days: int, source: str, by: int = 0, charge: str = "") -> None:
        self.store.payment_log.append({"telegram_id": telegram_id, "stars": stars, "days": days,
                                       "source": source, "by": by, "charge": charge, "refunded": False,
                                       "at": datetime.now(timezone.utc).isoformat()})
        del self.store.payment_log[:-PAYMENT_LOG_KEEP]

    # ------------------------------------------------------------ admin commands (ADMIN_TELEGRAM_IDS only)
    async def _target_user(self, arg: str) -> tuple[int, UserRecord | None] | None:
        try:
            target = int(arg.split()[0])
        except (IndexError, ValueError):
            return None
        return target, await self.services.users.get_by_telegram_id(target)

    async def _admin(self, user: UserRecord, action: str, arg: str) -> list[Out]:
        tg = user.telegram_id
        say = lambda text: [Out(tg, text[:4000])]
        usage_help = ("Admin buyruqlari:\n/stats — umumiy holat\n/users — oxirgi 20 foydalanuvchi\n"
                      "/grant <id> [kun] [plan] — Premium berish (standart 30)\n/revoke <id> — Premium olib tashlash\n"
                      "/refund <id> — oxirgi Stars to'lovini qaytarish\n"
                      "/ban <id> · /unban <id> — bloklash\n/feedbacks — oxirgi fikrlar\n/payments — oxirgi to'lovlar")
        users, usage = self.services.users, self.services.usage

        if action == "admin":
            return say(usage_help)

        if action == "stats":
            owners = list(self.store.owners.values())
            connected = sum(1 for o in owners if o.connection_id and o.can_reply)
            paid = banned = 0
            for owner in owners:
                record = await users.get_by_telegram_id(owner.telegram_id)
                if record is None:
                    continue
                banned += record.is_banned
                paid += await usage.plan_for(record.id) != "free"
            paid_rows = [p for p in self.store.payment_log if p.get("stars", 0) > 0]
            from app.bot.engagement import _s
            active = len(self.active_owners(f"{self.local_now():%Y-%m-%d}"))
            return say(f"📊 Foydalanuvchilar: {len(owners)}\nBiznes ulangan: {connected}\nPremium: {paid}\n"
                       f"Bloklangan: {banned}\n{_s(user.language_code)['active_7d']}: {active}\n"
                       f"To'lovlar: {len(paid_rows)} ta, jami {sum(p['stars'] for p in paid_rows)} Stars")

        if action == "users":
            rows = []
            for owner in list(self.store.owners.values())[-20:]:
                record = await users.get_by_telegram_id(owner.telegram_id)
                name = (record.first_name if record else None) or "?"
                plan = await usage.plan_for(record.id) if record else "free"
                flags = []
                if record and record.is_banned:
                    flags.append("BLOK")
                if owner.connection_id and owner.can_reply:
                    flags.append("ulangan")
                rows.append(f"{owner.telegram_id} {name} | {plan} | {', '.join(flags) or '-'}")
            return say("\n".join(rows) or "Hali foydalanuvchi yo'q")

        if action in ("grant", "revoke", "ban", "unban"):
            found = await self._target_user(arg)
            if found is None:
                return say(f"Foydalanish: /{action} <telegram_id>" + (" [kun]" if action == "grant" else ""))
            target, record = found
            if record is None:
                return say(f"Foydalanuvchi topilmadi: {target}")
            if action == "grant":
                parts = arg.split()
                raw_days = parts[1] if len(parts) > 1 else str(PREMIUM_DAYS)
                if not raw_days.isdecimal():  # a typo must not silently mean "30 days"
                    return say("Kun raqam bo'lishi kerak: /grant <id> [kun] [plan]")
                days = int(raw_days)
                if not 1 <= days <= 365:
                    return say("Kun 1 dan 365 gacha bo'lishi kerak")
                plan = parts[2] if len(parts) > 2 and parts[2] in SOLD else "pro"
                await self.activate(record, plan, days)
                self._log_payment(target, 0, days, f"admin:{tg}", by=tg)
                self.flush()  # a paid-for or granted plan is written at once
                return say(f"✅ {target} ga {days} kunlik Premium berildi")
            if action == "revoke":
                await usage.set_plan(record.id, "free", None)
                return say(f"✅ {target} dan Premium olib tashlandi")
            if target in self.settings.admin_telegram_ids:
                return say("Adminni bloklab bo'lmaydi")
            ok = await users.set_banned(target, action == "ban")
            return say(("🚫 bloklandi" if action == "ban" else "✅ blokdan chiqarildi") if ok else "Topilmadi")

        if action == "refund":
            found = await self._target_user(arg)
            if found is None:
                return say("Foydalanish: /refund <telegram_id>")
            target, record = found
            payment = next((p for p in reversed(self.store.payment_log)
                            if p["telegram_id"] == target and p.get("charge") and p.get("stars", 0) > 0), None)
            if record is None or payment is None:
                return say("Qaytariladigan Stars to'lovi topilmadi")
            if payment.get("refunded"):
                return say("Bu to'lov allaqachon qaytarilgan")
            # the refund itself runs in the bot layer; the plan is revoked only after Telegram confirms it
            return [Out(tg, "", mod=("refund", target, payment["charge"]), actor=tg,
                        fail=f"❌ {target} uchun Stars qaytarilmadi. Keyinroq qayta urinib ko'ring."),
                    Out(tg, f"↩️ {target} uchun {payment['stars']} ⭐ qaytarish yuborildi")]
        if action == "feedbacks":
            rows = [f"{f['at'][:16]} {f['name']} ({f['telegram_id']}):\n{f['text']}" for f in self.store.feedback[-10:]]
            return say("\n\n".join(reversed(rows)) or "Fikrlar yo'q")

        if action == "payments":
            rows = [f"{p['at'][:16]} {p['telegram_id']} · {p['stars']} Stars · {p['days']} kun · {p['source']}"
                    for p in self.store.payment_log[-10:]]
            return say("\n".join(reversed(rows)) or "To'lovlar yo'q")
        return say(usage_help)

    def _notify_once(self, tg: int, lang: str, key: str) -> list[Out]:
        mark = (tg, f"{key}:{self.local_now():%Y-%m-%d}")  # same day as _prune uses
        if mark in self._notified:
            return []
        self._notified.add(mark)
        return [Out(tg, t(lang, key))]
