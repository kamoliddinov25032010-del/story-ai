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
from datetime import datetime, timezone
from typing import Callable

from app.bot.engagement import TEMPLATES, digest_numbers, gap_key, repeated_questions
from app.bot.store import AssistantStore

MAX_INFO = 8000
MAX_DRAFT = 4000
MAX_POST = 2000
MAX_NOTE = 500
MAX_NOTES = 500  # per owner; the oldest notes are dropped first
MODES = ("off", "draft", "auto")
GROUP_MODES = ("mention", "all", "off")
REPLY_WHEN = ("", "inside", "outside")
SWITCHES = ("swear", "links", "flood", "clean")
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
                 deliver: Callable[[object], None] | None = None):
        self.store = store
        self.defaults = prices  # the bot's price defaults, used until the owner sets their own
        self.now = now
        # runs each call on the thread that owns the store (the bot's event loop in production)
        self._runner = runner or (lambda fn: fn())
        # sender(uid, draft_id) -> (status, outgoing message); deliver(message) sends it through Telegram
        self._sender = sender
        self._deliver = deliver
        self._lock = threading.Lock()
        self._routes = [
            ("GET", r"^/api/me$", self._me),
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
            ("POST", r"^/api/groups/(-?\d+)/night$", self._group_night),
            ("POST", r"^/api/groups/(-?\d+)/post$", self._group_post),
            ("GET", r"^/api/tariffs$", self._tariffs),
            ("GET", r"^/api/customers$", self._customers),
            ("POST", r"^/api/customers/(-?\d+)/note$", self._customer_note),
            ("GET", r"^/api/digest$", self._digest),
            ("GET", r"^/api/templates$", self._templates),
            ("POST", r"^/api/templates/([1-4])$", self._template_apply),
            ("GET", r"^/api/gaps$", self._gaps),
            ("POST", r"^/api/gaps/answer$", self._gap_answer),
        ]

    def handle(self, method: str, path: str, body: dict, uid: int) -> tuple[int, dict]:
        return self._runner(lambda: self._dispatch(method, path, body, uid))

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
        return {"drafts": drafts, "questions": questions}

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
        return {"info": self.store.owner(uid).info}

    def _digest(self, uid: int, body: dict) -> dict:
        return digest_numbers(self.store.owner(uid), datetime.now(timezone.utc))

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

    def _gap_answer(self, uid: int, body: dict) -> dict:
        owner = self.store.owner(uid)
        question = _text(body, "question", 200, required=True)
        answer = _text(body, "answer", 1000, required=True)
        entry = f"Savol: {question}\nJavob: {answer}"
        if len(owner.info) + len(entry) + 2 > MAX_INFO:
            raise ApiError(400, "Bilim bazasi to'lib qoldi. Matnni qisqartiring.")
        owner.info = f"{owner.info.rstrip()}\n\n{entry}" if owner.info else entry
        owner.gap_counts.pop(gap_key(question), None)  # answered, so it stops showing up
        return self._saved({"ok": True})

    def _kb_set(self, uid: int, body: dict) -> dict:
        self.store.owner(uid).info = _text(body, "info", MAX_INFO)
        return self._saved({"ok": True})

    def _stats(self, uid: int, body: dict) -> dict:
        owner = self.store.owner(uid)
        days = sorted(owner.days.items())[-14:]
        week_answered = sum(count for _, count in days[-7:])
        week_missed = sum(owner.unanswered_days.values())
        handled = week_answered + week_missed
        return {"answered": owner.answered, "week": week_answered,
                "pending": len(self._drafts_of(uid)) + len(owner.questions),
                "unanswered": len(owner.unanswered), "mode": owner.mode,
                "rate_week": round(100 * week_answered / handled) if handled else None,
                "days": [{"day": day, "count": count} for day, count in days],
                "missed_days": [{"day": day, "count": count} for day, count in sorted(owner.unanswered_days.items())],
                "digest": digest_numbers(owner, datetime.now(timezone.utc)),
                "gaps": repeated_questions(owner)}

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
                         "deleted": group.deleted, "muted": group.muted})
        return {"groups": rows}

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

    def _customers(self, uid: int, body: dict) -> dict:
        owner = self.store.owner(uid)
        now = self.now()
        people: dict[str, dict] = {}

        def touch(chat_id: object, who: str, text: str) -> None:
            if chat_id in (None, ""):
                return
            key = str(chat_id)
            row = people.setdefault(key, {"chat_id": key, "name": "", "messages": 0, "last": ""})
            row["messages"] += 1
            if who and not row["name"]:
                row["name"] = who
            if text:
                row["last"] = text[:200]

        for _, draft in self._drafts_of(uid):
            touch(draft.chat_id, draft.who, draft.question or draft.text)
        for question in owner.questions:
            touch(question.get("chat_id"), question.get("who", ""), question.get("text", ""))
        for row in people.values():
            row["muted"] = owner.muted_chats.get(row["chat_id"], 0) > now
            row["note"] = owner.customer_notes.get(row["chat_id"], "")
        rows = sorted(people.values(), key=lambda row: -row["messages"])[:100]
        return {"customers": rows}
