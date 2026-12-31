"""JSON API behind the Mini App.

Every route acts on the caller's own data only. Drafts, questions, groups and
customers are filtered by owner id, and any other id answers 404, so one owner
can never read or change another owner's data. The fields written here are the
same ones the bot's handlers write.
"""
from __future__ import annotations

import re
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Callable

from app.bot import profiles
from app.bot.guide import GUIDE
from app.bot.engagement import TEMPLATES, digest_numbers, gap_key, repeated_questions
from app.bot.premium import ANSWER_MAX, KEY_MAX, MILESTONES, QUICK_MAX
from app.bot.store import AssistantStore, answers_by_day, total_answers

MAX_INFO = 8000
MAX_DRAFT = 4000
MAX_POST = 2000
MAX_NOTE = 500
MAX_NOTES = 500  # per owner; the oldest notes are dropped first
MODES = ("off", "draft", "auto")
GROUP_MODES = ("mention", "all", "off")
REPLY_WHEN = ("", "inside", "outside")
SWITCHES = ("swear", "links", "flood", "clean")
PAUSE_HOURS = (0, 1, 3, 8)
MUTE_SECONDS = 24 * 3600
GAME_MAX_SCORE = 1_000_000
COMMAND_MAX = 2000
MINUTES_PER_ANSWER = 2  # the same estimate the weekly digest uses
PLANS = (("start", "Start"), ("plus", "Pro"), ("business", "Business"))
TIME = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def _minutes(value: object) -> int:
    match = TIME.match(value) if isinstance(value, str) else None
    if not match:
        raise ApiError(400, "Vaqt HH:MM ko'rinishida bo'lishi kerak")
    return int(match.group(1)) * 60 + int(match.group(2))


def _clock(minutes: int) -> str:
    return "" if minutes < 0 else "{:02d}:{:02d}".format(*divmod(minutes, 60))


def _text(body: dict, key: str, limit: int, required: bool = False) -> str:
    value = body.get(key, "")
    if not isinstance(value, str):
        raise ApiError(400, f"{key} matn bo'lishi kerak")
    value = value.strip()
    if required and not value:
        raise ApiError(400, "Matn bo'sh bo'lmasligi kerak")
    if len(value) > limit:
        raise ApiError(400, f"Matn {limit} belgidan oshmasin")
    return value


class MiniApi:
    def __init__(self, store: AssistantStore, prices: dict[str, int], now: Callable[[], float] = time.time,
                 runner: Callable[[Callable[[], object]], object] | None = None,
                 sender: Callable[[int, str], tuple[str, object]] | None = None,
                 deliver: Callable[[object], None] | None = None,
                 replier: Callable[[int, str, str], tuple[str, object]] | None = None,
                 premium: Callable[[int], bool] | None = None,
                 banned: Callable[[int], bool] | None = None,
                 unsubscribed: Callable[[int], bool] | None = None,
                 local_now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
                 info_limit: Callable[[int], int] | None = None,
                 news: Callable[[], list] | None = None,
                 command: Callable[[int, str], None] | None = None,
                 account=None):
        self.store = store
        self.defaults = prices  # the bot's price defaults, used until the owner sets their own
        self.now = now
        # runs each call on the thread that owns the store (the bot's event loop in production)
        self._runner = runner or (lambda fn: fn())
        # sender(uid, draft_id) -> (status, outgoing message); deliver(message) sends it through Telegram
        self._sender = sender
        self._deliver = deliver
        self._replier = replier  # replier(uid, question_id, text) -> (status, outgoing message)
        self._premium = premium  # premium(uid) and banned(uid) are asked from the request's own thread
        self._banned = banned
        self._unsubscribed = unsubscribed
        self._local_now = local_now  # the bot's clock: the per-day counters are keyed by its local date
        self._info_limit = info_limit  # info_limit(uid): the plan's knowledge size, asked like premium(uid)
        self._news_posts = news  # the bot's news list (it puts the built-in video in)
        self._command = command  # command(uid, text): "AI ga buyruq", answered in the bot chat
        self._account = account  # plan screen, payments and the reply test (miniapp/account.py)
        self._is_premium = False
        self._limit = MAX_INFO
        self._lock = threading.Lock()
        self._routes = [
            ("GET", r"^/api/me$", self._me),
            ("GET", r"^/api/home$", self._home),
            ("POST", r"^/api/pause$", self._pause),
            ("POST", r"^/api/questions/(\w+)/reply$", self._question_reply),
            ("GET", r"^/api/customers/(-?\d+)$", self._customer_get),
            ("POST", r"^/api/customers/(-?\d+)/mute$", self._customer_mute),
            ("GET", r"^/api/quick$", self._quick_get),
            ("POST", r"^/api/quick$", self._quick_set),
            ("POST", r"^/api/quick/delete$", self._quick_delete),
            ("GET", r"^/api/inbox$", self._inbox),
            ("POST", r"^/api/drafts/(\w+)/text$", self._draft_text),
            ("POST", r"^/api/drafts/(\w+)/send$", self._draft_send),
            ("POST", r"^/api/drafts/(\w+)/discard$", self._draft_discard),
            ("POST", r"^/api/questions/(\w+)/dismiss$", self._question_dismiss),
            ("GET", r"^/api/kb$", self._kb_get),
            ("POST", r"^/api/kb$", self._kb_set),
            ("GET", r"^/api/stats$", self._stats),
            ("POST", r"^/api/mode$", self._mode),
            ("GET", r"^/api/schedule$", self._schedule_get),
            ("POST", r"^/api/schedule$", self._schedule_set),
            ("GET", r"^/api/groups$", self._groups),
            ("POST", r"^/api/groups/(-?\d+)/settings$", self._group_settings),
            ("POST", r"^/api/groups/(-?\d+)/profile$", self._group_profile),
            ("GET", r"^/api/profile$", self._profile),
            ("POST", r"^/api/profile$", self._profile_set),
            ("POST", r"^/api/greeting$", self._greeting_set),
            ("POST", r"^/api/groups/(-?\d+)/night$", self._group_night),
            ("POST", r"^/api/groups/(-?\d+)/post$", self._group_post),
            ("GET", r"^/api/tariffs$", self._tariffs),
            ("GET", r"^/api/customers$", self._customers),
            ("POST", r"^/api/customers/(-?\d+)/note$", self._customer_note),
            ("GET", r"^/api/digest$", self._digest),
            ("GET", r"^/api/templates$", self._templates),
            ("POST", r"^/api/templates/([1-6])$", self._template_apply),
            ("GET", r"^/api/gaps$", self._gaps),
            ("POST", r"^/api/gaps/answer$", self._gap_answer),
            ("GET", r"^/api/news$", self._news),
            ("POST", r"^/api/news/(\w+)/send$", self._news_send),
            ("POST", r"^/api/agent$", self._agent),
            ("GET", r"^/api/guide$", self._guide),
            ("GET", r"^/api/game$", self._game),
            ("POST", r"^/api/game/score$", self._game_score),
        ]

    def handle(self, method: str, path: str, body: dict, uid: int) -> tuple[int, dict]:
        if self._banned is not None and self._banned(uid):
            return 403, {"error": "Hisobingiz bloklangan"}
        if self._unsubscribed is not None and self._unsubscribed(uid):
            return 403, {"error": "Avval botda majburiy obunani bajaring (/start)"}
        if path == "/api/account" or path.startswith("/api/account/"):
            if self._account is None:
                return 503, {"error": "Bu bo'lim hozir o'chiq"}
            return self._account.handle(method, path, body, uid)  # off the loop: it schedules itself there
        premium = bool(self._premium and path.startswith("/api/quick") and self._premium(uid))

        limited = self._info_limit and path.startswith(("/api/kb", "/api/gaps", "/api/questions"))
        limit = self._info_limit(uid) if limited else MAX_INFO

        def run() -> tuple[int, dict]:
            self._is_premium, self._limit = premium, limit
            return self._dispatch(method, path, body, uid)

        return self._runner(run)

    def _dispatch(self, method: str, path: str, body: dict, uid: int) -> tuple[int, dict]:
        for verb, pattern, fn in self._routes:
            match = re.match(pattern, path)
            if verb == method and match:
                with self._lock:
                    try:
                        return 200, fn(uid, body, *match.groups())
                    except ApiError as err:
                        return err.status, {"error": err.message}
        return 404, {"error": "Topilmadi"}

    # ------------------------------------------------------------ helpers
    def _saved(self, payload: dict) -> dict:
        self.store.save()
        return payload

    def _drafts_of(self, uid: int) -> list[tuple[str, object]]:
        return [(key, d) for key, d in self.store.drafts.items() if d.owner_id == uid]

    def _own_draft(self, uid: int, draft_id: str):
        draft = self.store.drafts.get(draft_id)
        if draft is None or draft.owner_id != uid:
            raise ApiError(404, "Topilmadi")
        return draft

    def _own_group(self, uid: int, chat: str):
        group = self.store.groups.get(int(chat))
        if group is None or group.owner_id != uid:
            raise ApiError(404, "Guruh topilmadi")
        return group

    # ------------------------------------------------------------ routes
    def _me(self, uid: int, body: dict) -> dict:
        owner = self.store.owner(uid)
        return {"telegram_id": uid, "mode": owner.mode, "answered": owner.answered,
                "pending": len(self._drafts_of(uid)) + len(owner.questions)}

    def _inbox(self, uid: int, body: dict) -> dict:
        drafts = [{"id": key, "chat_id": str(d.chat_id), "who": d.who, "question": d.question, "text": d.text}
                  for key, d in self._drafts_of(uid)]
        questions = [{"id": q.get("id", ""), "chat_id": str(q.get("chat_id", "")),
                      "who": q.get("who", ""), "text": q.get("text", "")}
                     for q in self.store.owner(uid).questions]
        quick = [{"key": key, "answer": answer} for key, answer in self.store.owner(uid).quick.items()]
        return {"drafts": drafts[::-1], "questions": questions[::-1], "quick": quick}

    def _draft_text(self, uid: int, body: dict, draft_id: str) -> dict:
        draft = self._own_draft(uid, draft_id)
        draft.text = _text(body, "text", MAX_DRAFT, required=True)
        return self._saved({"ok": True})

    def _draft_send(self, uid: int, body: dict, draft_id: str) -> dict:
        if self._sender is None or self._deliver is None:
            raise ApiError(503, "Yuborish hozir o'chiq")
        draft = self._own_draft(uid, draft_id)
        if "text" in body:  # the owner may send the edited text without saving first
            draft.text = _text(body, "text", MAX_DRAFT, required=True)
        status, message = self._sender(uid, draft_id)
        if status == "expired":
            raise ApiError(404, "Topilmadi")
        if status == "not_connected":
            raise ApiError(409, "Biznes ulanishi yo'q yoki javob berish ruxsati yo'q")
        self._deliver(message)  # the bot sends it on its own loop, after this response
        return self._saved({"ok": True})

    def _draft_discard(self, uid: int, body: dict, draft_id: str) -> dict:
        self._own_draft(uid, draft_id)
        del self.store.drafts[draft_id]
        return self._saved({"ok": True})

    def _question_dismiss(self, uid: int, body: dict, question_id: str) -> dict:
        owner = self.store.owner(uid)
        kept = [q for q in owner.questions if q.get("id") != question_id]
        if len(kept) == len(owner.questions):
            raise ApiError(404, "Topilmadi")
        owner.questions = kept
        return self._saved({"ok": True})

    def _kb_get(self, uid: int, body: dict) -> dict:
        return {"info": self.store.owner(uid).info, "limit": self._limit}

    def _digest(self, uid: int, body: dict) -> dict:
        return digest_numbers(self.store.owner(uid), self._local_now())

    def _templates(self, uid: int, body: dict) -> dict:
        owner = self.store.owner(uid)
        return {"busy": bool(owner.info),
                "items": [{"key": key, "title": title, "info": info} for key, (title, info) in TEMPLATES.items()]}

    def _template_apply(self, uid: int, body: dict, key: str) -> dict:
        owner = self.store.owner(uid)
        if owner.info:  # never overwrite what the owner already wrote
            raise ApiError(409, "Bilim bazasida matn bor. Shablonni qo'llash uchun avval uni bo'shating.")
        owner.info = TEMPLATES[key][1]
        return self._saved({"ok": True})

    def _gaps(self, uid: int, body: dict) -> dict:
        return {"items": repeated_questions(self.store.owner(uid))}

    def _learn(self, owner, question: str, answer: str) -> bool:
        """Append a question and answer to the knowledge base; False when it does not fit."""
        entry = f"Savol: {question}\nJavob: {answer}"
        if len(owner.info) + len(entry) + 2 > self._limit:
            return False
        owner.info = f"{owner.info.rstrip()}\n\n{entry}" if owner.info else entry
        owner.gap_counts.pop(gap_key(question), None)  # answered, so it stops showing up
        return True

    def _gap_answer(self, uid: int, body: dict) -> dict:
        question = _text(body, "question", 200, required=True)
        answer = _text(body, "answer", 1000, required=True)
        if not self._learn(self.store.owner(uid), question, answer):
            raise ApiError(400, "Bilim bazasi to'lib qoldi. Matnni qisqartiring.")
        return self._saved({"ok": True})

    def _question_reply(self, uid: int, body: dict, question_id: str) -> dict:
        if self._replier is None or self._deliver is None:
            raise ApiError(503, "Yuborish hozir o'chiq")
        text = _text(body, "text", MAX_DRAFT, required=True)
        owner = self.store.owner(uid)
        question = next((q for q in owner.questions if q.get("id") == question_id), None)
        if question is None:
            raise ApiError(404, "Bu savol allaqachon yopilgan")
        status, message = self._replier(uid, question_id, text)
        if status == "expired":
            raise ApiError(404, "Bu savol allaqachon yopilgan")
        if status == "not_connected":
            raise ApiError(409, "Biznes ulanishi yo'q yoki javob berish ruxsati yo'q")
        learned = bool(body.get("learn")) and self._learn(owner, question.get("text", "")[:200], text[:1000])
        self._deliver(message)
        return self._saved({"ok": True, "learned": learned})

    def _kb_set(self, uid: int, body: dict) -> dict:
        owner = self.store.owner(uid)
        # text saved on a bigger plan may still be shortened after that plan ends
        owner.info = _text(body, "info", max(self._limit, len(owner.info)))
        return self._saved({"ok": True})

    def _week(self, owner) -> list[dict]:
        """The last seven local days, today last, with zeros for quiet days."""
        today = self._local_now().date()
        answered = answers_by_day(owner)
        days = [f"{today - timedelta(days=back):%Y-%m-%d}" for back in range(6, -1, -1)]
        return [{"day": day, "count": answered.get(day, 0), "missed": owner.unanswered_days.get(day, 0)}
                for day in days]

    def _stats(self, uid: int, body: dict) -> dict:
        owner = self.store.owner(uid)
        week = self._week(owner)
        answered, missed = sum(d["count"] for d in week), sum(d["missed"] for d in week)
        total = total_answers(owner)
        return {"today": week[-1]["count"], "week": answered, "missed": missed, "total": total,
                "hours": round(total * MINUTES_PER_ANSWER / 60, 1),
                "pending": len(self._drafts_of(uid)) + len(owner.questions),
                "rate_week": round(100 * answered / (answered + missed)) if answered + missed else None,
                "answered": week[-1]["count"], "days": week,
                "missed_days": [{"day": d["day"], "count": d["missed"]} for d in week if d["missed"]],
                "digest": digest_numbers(owner, self._local_now()),
                "gaps": repeated_questions(owner)}

    def _home(self, uid: int, body: dict) -> dict:
        owner = self.store.owner(uid)
        stats = self._stats(uid, body)
        waiting = [{"who": d.who, "text": d.question or d.text, "kind": "draft"}
                   for _, d in self._drafts_of(uid)]
        waiting += [{"who": q.get("who", ""), "text": q.get("text", ""), "kind": "question"}
                    for q in owner.questions]
        total = stats["total"]
        return {"mode": owner.mode, "paused_until": owner.paused_until if owner.paused_until > self.now() else 0,
                "today": stats["today"], "week": stats["week"], "days": stats["days"],
                "total": total, "hours": stats["hours"], "pending": len(waiting), "waiting": waiting[::-1][:3],
                "next_milestone": next((m for m in MILESTONES if m > total), None),
                "gaps": len(stats["gaps"]),
                "setup": {"connected": bool(owner.connection_id and owner.can_reply), "kb": bool(owner.info.strip()),
                          "mode": owner.mode != "off", "hours": owner.work_start >= 0}}

    def _pause(self, uid: int, body: dict) -> dict:
        hours = body.get("hours")
        if type(hours) is not int or hours not in PAUSE_HOURS:
            raise ApiError(400, "Noto'g'ri muddat")
        owner = self.store.owner(uid)
        owner.paused_until = self.now() + hours * 3600 if hours else 0
        return self._saved({"paused_until": owner.paused_until})

    def _mode(self, uid: int, body: dict) -> dict:
        mode = body.get("mode")
        if mode not in MODES:
            raise ApiError(400, "Noto'g'ri rejim")
        self.store.owner(uid).mode = mode
        return self._saved({"mode": mode})

    def _schedule_get(self, uid: int, body: dict) -> dict:
        owner = self.store.owner(uid)
        return {"work_start": _clock(owner.work_start), "work_end": _clock(owner.work_end),
                "reply_when": owner.reply_when}

    def _schedule_set(self, uid: int, body: dict) -> dict:
        owner = self.store.owner(uid)
        reply_when = body.get("reply_when", "")
        if reply_when not in REPLY_WHEN:
            raise ApiError(400, "Noto'g'ri tanlov")
        start_text, end_text = body.get("work_start", ""), body.get("work_end", "")
        if not start_text and not end_text:
            owner.work_start = owner.work_end = -1
            owner.reply_when = ""
        else:
            start, end = _minutes(start_text), _minutes(end_text)
            if start == end:
                raise ApiError(400, "Boshlanish va tugash bir xil bo'lmasin")
            owner.work_start, owner.work_end, owner.reply_when = start, end, reply_when
        return self._saved({"work_start": _clock(owner.work_start), "work_end": _clock(owner.work_end),
                            "reply_when": owner.reply_when})

    def _groups(self, uid: int, body: dict) -> dict:
        rows = []
        for group in self.store.groups.values():
            if group.owner_id != uid:
                continue
            rows.append({"chat_id": str(group.chat_id), "title": group.title or "Guruh", "mode": group.mode,
                         "swear": group.swear, "links": group.links, "flood": group.flood, "clean": group.clean,
                         "night_start": _clock(group.night_start), "night_end": _clock(group.night_end),
                         "daily_time": _clock(group.daily_time), "daily_text": group.daily_text,
                         "deleted": group.deleted, "muted": group.muted, "profile": group.profile})
        return {"groups": rows, "profiles": self._profile_choices()}

    @staticmethod
    def _profile_choices() -> list[dict]:
        # the Mini App is in Uzbek: its labels are the Uzbek titles
        return [{"key": key, "title": profiles.PROFILES[key]["title"][0]} for key in profiles.KEYS]

    def _profile(self, uid: int, body: dict) -> dict:
        owner = self.store.owner(uid)
        return {"profile": owner.profile, "greet": owner.greet_new, "profiles": self._profile_choices()}

    def _profile_set(self, uid: int, body: dict) -> dict:
        key = body.get("key")
        if not isinstance(key, str) or not profiles.apply(self.store.owner(uid), key):
            raise ApiError(400, "Bunday soha yo'q")
        return self._saved(self._profile(uid, body))

    def _greeting_set(self, uid: int, body: dict) -> dict:
        if not isinstance(body.get("on"), bool):
            raise ApiError(400, "on rost yoki yolg'on bo'lishi kerak")
        owner = self.store.owner(uid)
        owner.greet_new = body["on"]
        return self._saved(self._profile(uid, body))

    def _group_profile(self, uid: int, body: dict, chat: str) -> dict:
        group = self._own_group(uid, chat)
        key = body.get("key", "")
        if key != "" and key not in profiles.PROFILES:  # "" = use the owner's profile
            raise ApiError(400, "Bunday soha yo'q")
        group.profile = key
        return self._saved({"ok": True, "profile": group.profile})

    def _group_settings(self, uid: int, body: dict, chat: str) -> dict:
        group = self._own_group(uid, chat)
        for key in SWITCHES:
            if key in body:
                if not isinstance(body[key], bool):
                    raise ApiError(400, f"{key} rost yoki yolg'on bo'lishi kerak")
                setattr(group, key, body[key])
        if "mode" in body:
            if body["mode"] not in GROUP_MODES:
                raise ApiError(400, "Noto'g'ri AI javob rejimi")
            group.mode = body["mode"]
        return self._saved({"ok": True})

    def _group_night(self, uid: int, body: dict, chat: str) -> dict:
        group = self._own_group(uid, chat)
        start_text, end_text = body.get("start", ""), body.get("end", "")
        if not start_text and not end_text:
            group.night_start = group.night_end = -1
        else:
            start, end = _minutes(start_text), _minutes(end_text)
            if start == end:
                raise ApiError(400, "Boshlanish va tugash bir xil bo'lmasin")
            group.night_start, group.night_end = start, end
        return self._saved({"ok": True})

    def _group_post(self, uid: int, body: dict, chat: str) -> dict:
        group = self._own_group(uid, chat)
        time_text = body.get("time", "")
        if not time_text and _text(body, "text", MAX_POST):  # do not silently throw the typed text away
            raise ApiError(400, "Post vaqtini tanlang")
        if not time_text:
            group.daily_time, group.daily_text, group.daily_sent = -1, "", ""
        else:
            minutes = _minutes(time_text)
            text = _text(body, "text", MAX_POST, required=True)
            group.daily_time, group.daily_text, group.daily_sent = minutes, text, ""
        return self._saved({"ok": True})

    def _tariffs(self, uid: int, body: dict) -> dict:
        prices = self.store.growth.get("prices", {})
        plans = [{"id": pid, "name": name, "price": int(prices.get(pid) or self.defaults[pid])}
                 for pid, name in PLANS]
        return {"plans": plans}

    def _customer_note(self, uid: int, body: dict, chat: str) -> dict:
        owner = self.store.owner(uid)
        note = _text(body, "note", MAX_NOTE)
        if note:
            owner.customer_notes[chat] = note
            while len(owner.customer_notes) > MAX_NOTES:  # dicts keep insertion order: drop the oldest
                del owner.customer_notes[next(iter(owner.customer_notes))]
        else:
            owner.customer_notes.pop(chat, None)
        return self._saved({"note": note})

    def _people(self, uid: int) -> dict[str, dict]:
        """Every customer chat this owner has: seen, waiting, remembered or annotated."""
        owner = self.store.owner(uid)
        people: dict[str, dict] = {}

        def person(chat_id: object) -> dict:
            key = str(chat_id)
            return people.setdefault(key, {"chat_id": key, "name": "", "last": "", "last_role": "customer",
                                           "at": 0, "messages": 0, "waiting": False})

        for key, pairs in self.store.histories.items():
            owner_id, chat_id = key.split(":", 1)
            if owner_id == str(uid) and pairs:
                role, text = pairs[-1]
                person(chat_id).update(last=text[:200], last_role=role)
        for chat_id, contact in owner.contacts.items():
            person(chat_id).update(name=contact.get("name", ""), at=contact.get("at", 0))
        pending = [(d.chat_id, d.who, d.question or d.text) for _, d in self._drafts_of(uid)]
        pending += [(q.get("chat_id"), q.get("who", ""), q.get("text", "")) for q in owner.questions]
        for chat_id, who, text in pending:
            if chat_id in (None, ""):
                continue
            row = person(chat_id)
            row.update(waiting=True, messages=row["messages"] + 1,  # messages still waiting for an answer
                       name=row["name"] or who, last=row["last"] or text[:200])
        for chat_id in owner.customer_notes:
            person(chat_id)
        now = self.now()
        for chat_id, row in people.items():
            row["muted"] = owner.muted_chats.get(chat_id, 0) > now
            row["note"] = owner.customer_notes.get(chat_id, "")
        return people

    def _customers(self, uid: int, body: dict) -> dict:
        rows = sorted(self._people(uid).values(), key=lambda row: (not row["waiting"], -row["at"]))
        return {"customers": rows[:200], "total": len(rows)}

    def _customer_get(self, uid: int, body: dict, chat: str) -> dict:
        row = self._people(uid).get(chat)
        if row is None:  # also covers another owner's customer
            raise ApiError(404, "Mijoz topilmadi")
        history = [{"role": role, "text": text} for role, text in self.store.histories.get(f"{uid}:{chat}", [])]
        return {**row, "history": history}

    def _customer_mute(self, uid: int, body: dict, chat: str) -> dict:
        if chat not in self._people(uid):
            raise ApiError(404, "Mijoz topilmadi")
        muted = body.get("muted")
        if not isinstance(muted, bool):
            raise ApiError(400, "muted rost yoki yolg'on bo'lishi kerak")
        owner = self.store.owner(uid)
        if muted:
            owner.muted_chats[chat] = self.now() + MUTE_SECONDS
        else:
            owner.muted_chats.pop(chat, None)
        return self._saved({"muted": muted})

    # ------------------------------------------------------------ ready-made answers (paid, as in the bot)
    def _quick_get(self, uid: int, body: dict) -> dict:
        quick = self.store.owner(uid).quick
        return {"premium": self._is_premium, "limit": QUICK_MAX,
                "items": [{"key": key, "answer": answer} for key, answer in quick.items()]}

    def _quick_set(self, uid: int, body: dict) -> dict:
        if not self._is_premium:
            raise ApiError(402, "Tayyor javoblar pullik tarifda ishlaydi")
        key = _text(body, "key", KEY_MAX, required=True).casefold()
        answer = _text(body, "answer", ANSWER_MAX, required=True)
        quick = self.store.owner(uid).quick
        if key not in quick and len(quick) >= QUICK_MAX:
            raise ApiError(400, f"Ko'pi bilan {QUICK_MAX} ta tayyor javob saqlanadi")
        quick[key] = answer
        return self._saved({"ok": True})

    def _quick_delete(self, uid: int, body: dict) -> dict:
        if self.store.owner(uid).quick.pop(_text(body, "key", KEY_MAX, required=True).casefold(), None) is None:
            raise ApiError(404, "Topilmadi")
        return self._saved({"ok": True})

    # ------------------------------------------------------------ news, AI commands, guide, game
    def _posts(self) -> list:
        return self._news_posts() if self._news_posts else self.store.growth.get("news", [])

    def _news(self, uid: int, body: dict) -> dict:
        # Telegram file ids stay on the server
        return {"items": [{"id": p["id"], "kind": p["kind"], "text": p["text"], "at": p["at"]}
                          for p in reversed(self._posts())]}

    def _news_send(self, uid: int, body: dict, post_id: str) -> dict:
        if self._deliver is None:
            raise ApiError(503, "Yuborish hozir o'chiq")
        post = next((p for p in self._posts() if p["id"] == post_id), None)
        if post is None:
            raise ApiError(404, "Yangilik topilmadi")
        from app.bot.assistant import Out

        self._deliver(Out(uid, post["text"], post=post))  # only ever to the person who asked
        return {"ok": True}

    def _agent(self, uid: int, body: dict) -> dict:
        if self._command is None:
            raise ApiError(503, "AI buyruq hozir o'chiq")
        self._command(uid, _text(body, "text", COMMAND_MAX, required=True))
        return {"ok": True}

    def _guide(self, uid: int, body: dict) -> dict:
        # the Mini App is in Uzbek
        return {"chapters": [{"title": chapter["uz"][0], "body": chapter["uz"][1]} for chapter in GUIDE.values()]}

    def _game(self, uid: int, body: dict) -> dict:
        scores = self.store.growth.get("game", {})
        mine = scores.get(str(uid), 0)
        ranked = sorted(scores.items(), key=lambda pair: -pair[1])
        return {"best": mine, "players": len(scores),
                "rank": 1 + sum(1 for value in scores.values() if value > mine) if mine else 0,
                # no names: players do not learn who else uses the bot
                "top": [{"score": value, "mine": key == str(uid)} for key, value in ranked[:5]]}

    def _game_score(self, uid: int, body: dict) -> dict:
        score = body.get("score")
        # sent by the player's own phone, so it can be faked: it is only for fun and unlocks nothing
        if type(score) is not int or not 0 <= score <= GAME_MAX_SCORE:
            raise ApiError(400, "Noto'g'ri natija")
        if score > self.store.growth.get("game", {}).get(str(uid), 0):
            self.store.growth.setdefault("game", {})[str(uid)] = score
            self.store.save()
        return self._game(uid, body)
