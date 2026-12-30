"""Owner settings, business connections and Star payments, kept in one JSON file."""
from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

log = logging.getLogger("storyai.store")
WRITE_INTERVAL_SECONDS = 5.0


@dataclass
class Draft:
    owner_id: int
    connection_id: str
    chat_id: int
    text: str
    who: str = ""  # the customer's name, shown again when the draft is edited
    question: str = ""  # the customer's message the draft answers


@dataclass
class Group:
    chat_id: int
    owner_id: int
    title: str = ""
    mode: str = "mention"  # AI answers: mention | all | off
    swear: bool = False  # moderation switches
    links: bool = False
    flood: bool = False
    clean: bool = False  # remove "joined"/"left" service messages
    welcome: str = ""
    words: list[str] = field(default_factory=list)
    warns: dict[str, int] = field(default_factory=dict)
    night_start: int = -1
    night_end: int = -1
    daily_time: int = -1
    daily_text: str = ""
    daily_sent: str = ""
    last_post: int = 0
    deleted: int = 0
    profile: str = ""  # business profile of this chat; "" = the owner's profile (see bot/profiles.py)
    muted: int = 0
    recent: list[list[int]] = field(default_factory=list)  # [message id, unix time, sender]: for cleaning


@dataclass
class Owner:
    telegram_id: int
    info: str = ""  # the knowledge base the replies are built from
    mode: str = "draft"  # off | draft | auto
    connection_id: str = ""
    can_reply: bool = False
    rights: list[str] = field(default_factory=list)  # profile parts the bot may edit: name, bio, photo
    work_start: int = -1  # minutes after local midnight, -1 = not set
    work_end: int = -1
    reply_when: str = ""  # "" always | inside | outside work hours
    bio_work: str = ""
    bio_off: str = ""
    bio_applied: str = ""
    tone: str = "normal"
    quick: dict[str, str] = field(default_factory=dict)
    stats_day: str = ""
    answered: int = 0
    unanswered: list[str] = field(default_factory=list)
    report_sent: str = ""
    unanswered_days: dict[str, int] = field(default_factory=dict)  # unanswered questions per past day
    days: dict[str, int] = field(default_factory=dict)  # answers per past day, for the weekly view
    paused_until: float = 0  # unix time
    customer_notes: dict[str, str] = field(default_factory=dict)  # chat id -> owner's private note about the customer
    muted_chats: dict[str, float] = field(default_factory=dict)  # chat id -> unix time until which the bot stays silent
    questions: list[dict] = field(default_factory=list)  # customer questions waiting for the owner: id, chat_id, connection_id, who, text
    presets: dict[str, dict[str, str]] = field(default_factory=dict)  # profile templates
    rotate_bios: list[str] = field(default_factory=list)
    rotate_hours: int = 0
    rotate_index: int = -1
    rotate_at: float = 0
    name_work: str = ""  # "First|Last"
    name_off: str = ""
    name_applied: str = ""
    photo_work: str = ""  # Telegram file ids
    photo_off: str = ""
    photo_applied: str = ""
    profile: str = ""  # business profile: education | shop | clinic | salon | other; "" = not chosen yet
    news_off: bool = False  # the reader switched news announcements off
    greet_new: bool = False  # send a short greeting to a customer who writes for the first time
    greet_lang: str = "uz"  # language of that greeting, the one the owner used when switching it on
    setup_step: int = -1  # -1 = not in the setup wizard; otherwise the question index
    setup_answers: list[str] = field(default_factory=list)
    quiz_score: int = 0  # daily quiz points
    quiz_day: str = ""  # last day a point was taken (ISO date)
    quiz_streak: int = 0  # correct answers on consecutive days
    digest_week: str = ""  # ISO week the weekly digest was sent for
    gap_counts: dict[str, int] = field(default_factory=dict)  # normalised unanswered question -> times asked
    gap_alerted: dict[str, str] = field(default_factory=dict)  # question -> ISO week it was reported in
    milestones_due: list[int] = field(default_factory=list)  # answer counts to celebrate on the next tick
    gap_suggestions: dict[str, str] = field(default_factory=dict)  # gap_hash -> AI draft awaiting approval
    open_chats: dict[str, dict] = field(default_factory=dict)  # chat id -> last customer message {at, who, text}
    lead_alerted: dict[str, str] = field(default_factory=dict)  # chat id -> week a stale price lead was reported
    quiz_streak_day: str = ""  # day of the last correct answer
    total_answered: int = 0  # all answers ever; `answered` above is only today's
    contacts: dict[str, dict] = field(default_factory=dict)  # chat id -> {name, at}: who wrote, newest last


def answers_by_day(owner: Owner) -> dict[str, int]:
    """Answers per day including the current one (`days` holds only finished days)."""
    counts = dict(owner.days)
    if owner.stats_day and owner.answered:
        counts[owner.stats_day] = owner.answered
    return counts


def total_answers(owner: Owner) -> int:
    """All answers ever. Data saved before `total_answered` existed is estimated from the recent days."""
    return owner.total_answered or sum(answers_by_day(owner).values())


class AssistantStore:
    """Owner data. Kept in memory; saved to the SQLite database when one is given, else to the JSON file."""

    def __init__(self, path: str = "", db=None):
        self._path = Path(path) if path else None
        self._db = db
        self.owners: dict[int, Owner] = {}
        self.groups: dict[int, Group] = {}
        self.growth: dict = {}  # prices, trials, promo codes, referrals, ad links (JSON values only)
        self.payments: set[str] = set()
        self.drafts: dict[str, Draft] = {}  # pending replies waiting for the owner's "send"
        self.feedback: list[dict] = []  # {telegram_id, name, text, at}
        self.payment_log: list[dict] = []  # {telegram_id, stars, days, source, at, charge}
        self.histories: dict[str, list] = {}  # "owner:chat" -> last messages as [role, text]
        self._dirty = False
        self._last_write = float("-inf")
        if db is not None and db.count("owners") > 0:
            self._from_tables(db)
        elif self._path and self._path.exists():
            self._from_json(json.loads(self._path.read_text(encoding="utf-8")))
            if db is not None:  # first start with the database: move the JSON data into it
                self._dirty = True
                self.flush()

    def _from_json(self, data: dict) -> None:
        self.owners = {row["telegram_id"]: Owner(**row) for row in data["owners"]}
        self.payments = set(data["payments"])
        self.groups = {row["chat_id"]: Group(**row) for row in data.get("groups", [])}
        self.drafts = {key: Draft(**row) for key, row in data.get("drafts", {}).items()}
        self.feedback = data.get("feedback", [])
        self.growth = data.get("growth", {})
        self.payment_log = data.get("payment_log", [])
        self.histories = data.get("histories", {})

    def _from_tables(self, db) -> None:
        self.owners = {int(k): Owner(**row) for k, row in db.load("owners").items()}
        self.payments = set(db.load("payments"))
        self.groups = {int(k): Group(**row) for k, row in db.load("groups").items()}
        self.drafts = {k: Draft(**row) for k, row in db.load("drafts").items()}
        self.feedback = [row for _, row in sorted(db.load("feedback").items(), key=lambda kv: int(kv[0]))]
        self.payment_log = [row for _, row in sorted(db.load("payment_log").items(), key=lambda kv: int(kv[0]))]
        self.growth = db.load("growth").get("all", {})
        self.histories = db.load("histories")

    def owner(self, telegram_id: int) -> Owner:
        return self.owners.setdefault(telegram_id, Owner(telegram_id))

    def by_connection(self, connection_id: str) -> Owner | None:
        return next((o for o in self.owners.values() if o.connection_id == connection_id), None)

    def save(self) -> None:
        """Throttled: the whole file is rewritten at most every WRITE_INTERVAL_SECONDS. Call flush() for a hard write."""
        self._dirty = True
        if time.monotonic() - self._last_write >= WRITE_INTERVAL_SECONDS:
            self.flush()

    def flush(self) -> None:
        """Write now if anything changed (payments, shutdown, the periodic tick)."""
        if self._db is None and not self._path:
            return
        if not self._dirty:
            return
        self._dirty = False
        self._last_write = time.monotonic()
        if self._db is not None:
            self._db.replace_tables({
                "owners": {str(o.telegram_id): asdict(o) for o in self.owners.values()},
                "payments": {p: {} for p in self.payments},
                "groups": {str(g.chat_id): asdict(g) for g in self.groups.values()},
                "drafts": {k: asdict(d) for k, d in self.drafts.items()},
                "feedback": {str(i): row for i, row in enumerate(self.feedback)},
                "payment_log": {str(i): row for i, row in enumerate(self.payment_log)},
                "growth": {"all": self.growth},
                "histories": self.histories,
            })
            return
        data = json.dumps({"owners": [asdict(o) for o in self.owners.values()],
                           "payments": sorted(self.payments),
                           "groups": [asdict(g) for g in self.groups.values()],
                           "drafts": {k: asdict(d) for k, d in self.drafts.items()},
                           "feedback": self.feedback, "growth": self.growth, "payment_log": self.payment_log,
                           "histories": self.histories},
                          ensure_ascii=False)
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(data, encoding="utf-8")
            os.replace(tmp, self._path)
        except OSError:
            self._dirty = True
            log.exception("could not save %s", self._path)
