"""Premium conveniences: profile editing, work hours, quick replies, reply style, daily report."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from app.bot.plans import NEEDS
from app.bot.store import Owner, total_answers
from app.bot.texts import t
from app.repositories import UserRecord

COMMANDS = ("name", "bio", "photo", "biotime", "hours", "quick", "style", "report")
BIO_MAX = 140  # Telegram's limit for a business account bio
NAME_MAX = 64
QUICK_MAX, KEY_MAX, ANSWER_MAX = 30, 50, 1000
UNANSWERED_MAX = 10
REPORT_HOUR = 21  # local time
MILESTONES = (10, 50, 100, 500, 1000, 5000)  # answer counts worth a short congratulation
TONES = ("normal", "formal", "friendly", "short")
HOURS = re.compile(r"^(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})$")


def parse_hours(text: str) -> tuple[int, int] | None:
    """'09:00-18:00' as minutes after midnight; the end may be past midnight."""
    match = HOURS.match(text)
    if not match:
        return None
    h1, m1, h2, m2 = map(int, match.groups())
    if max(h1, h2) > 23 or max(m1, m2) > 59 or (h1, m1) == (h2, m2):
        return None
    return h1 * 60 + m1, h2 * 60 + m2


def in_work_hours(owner: Owner, now: datetime) -> bool:
    minute = now.hour * 60 + now.minute
    start, end = owner.work_start, owner.work_end
    return start <= minute < end if start < end else minute >= start or minute < end


UZ_ENDINGS = r"(?:(?:lari|ingiz|i)(?:ni|ga|da|dan)?|ni|ga|da|dan)?"


def quick_answer(owner: Owner, message: str) -> str:
    """The answer for the longest keyword found as a whole word in the message."""
    text = message.casefold()
    for key in sorted(owner.quick, key=len, reverse=True):
        ending = UZ_ENDINGS if len(key) >= 4 and key[-1].isascii() else ""
        if re.search(rf"(?<!\w){re.escape(key)}{ending}(?!\w)", text):
            return owner.quick[key]
    return ""


class PremiumFeatures:
    """Mixed into `Assistant`, which provides store, services, settings and `now`."""

    def local_now(self) -> datetime:
        return self.now().astimezone(timezone(timedelta(hours=self.settings.usage_utc_offset_hours)))

    async def is_premium(self, user: UserRecord) -> bool:
        return await self.services.usage.plan_for(user.id) != "free"

    def _today(self, owner: Owner) -> str:
        """Start a fresh set of counters when the local day changes."""
        today = f"{self.local_now():%Y-%m-%d}"
        if owner.stats_day != today:
            if owner.stats_day:
                owner.days = dict(sorted({**owner.days, owner.stats_day: owner.answered}.items())[-7:])
            owner.stats_day, owner.answered, owner.unanswered = today, 0, []
        return today

    def count_answer(self, owner: Owner) -> None:
        self._today(owner)
        total = total_answers(owner) + 1
        owner.answered += 1
        owner.total_answered = total
        if total in MILESTONES:  # the scheduler tells the owner about it, see engagement_tick
            owner.milestones_due.append(total)

    def count_unanswered(self, owner: Owner, who: str, message: str) -> None:
        today = self._today(owner)
        owner.unanswered = (owner.unanswered + [f"{who}: {message[:100]}"])[-UNANSWERED_MAX:]
        owner.unanswered_days[today] = owner.unanswered_days.get(today, 0) + 1
        owner.unanswered_days = dict(sorted(owner.unanswered_days.items())[-7:])
        self.note_gap(owner, message)

    def report_text(self, owner: Owner, lang: str) -> str:
        self._today(owner)
        questions = "\n".join(f"• {q}" for q in owner.unanswered) or "—"
        return t(lang, "report", answered=owner.answered, questions=questions)

    async def premium_command(self, user: UserRecord, action: str, arg: str) -> list:
        from app.bot.assistant import Out  # assistant imports this module

        lang, tg = user.language_code, user.telegram_id
        owner = self.store.owner(tg)
        say = lambda key, **kw: [Out(tg, t(lang, key, **kw))]
        if not await self.allowed(user, action):
            need = NEEDS.get(action, 1)
            return [Out(tg, t(lang, "premium_only"), buttons=self.plan_buttons(lang, need))]

        if action in ("name", "bio", "photo"):
            if not owner.connection_id or action not in owner.rights:
                return say("no_right")
            if action == "photo":
                self._waiting_photo.add(tg)
                return say("send_photo")
            if action == "name":
                first, _, last = (part.strip() for part in arg.partition("|"))
                if not first or max(len(first), len(last)) > NAME_MAX:
                    return say("name_usage")
                return [self.profile_change(owner, lang, "name", (first, last))]
            if not arg or len(arg) > BIO_MAX:
                return say("bio_usage", limit=BIO_MAX)
            return [self.profile_change(owner, lang, "bio", "" if arg == "-" else arg)]

        if action == "biotime":
            which, _, text = arg.partition(" ")
            text = text.strip()
            if which == "stop":
                owner.bio_work = owner.bio_off = owner.bio_applied = ""
                return say("biotime_off")
            if which not in ("work", "off") or not text or len(text) > BIO_MAX:
                return say("biotime_usage", limit=BIO_MAX)
            setattr(owner, "bio_work" if which == "work" else "bio_off", text)
            owner.bio_applied = ""
            owner.rotate_hours = 0  # one bio automation at a time: the time-of-day bio replaces the rotation
            if owner.work_start < 0 or "bio" not in owner.rights:
                return say("biotime_needs")
            return say("saved")

        if action == "hours":
            if arg == "off":
                owner.work_start = owner.work_end = -1
                owner.reply_when = ""
                return say("saved")
            hours = parse_hours(arg)
            if not hours:
                return say("hours_usage")
            owner.work_start, owner.work_end = hours
            owner.bio_applied = ""
            return [Out(tg, t(lang, "hours_when"), buttons=[
                [(t(lang, "when_" + (w or "always")), f"when:{w}")] for w in ("inside", "outside", "")])]

        if action == "quick":
            if arg.startswith("del "):
                return say("saved" if owner.quick.pop(arg[4:].strip().casefold(), None) else "quick_missing")
            key, sep, answer = arg.partition("=")
            key, answer = key.strip().casefold(), answer.strip()
            if not sep:
                items = "\n".join(f"• {k} → {v[:60]}" for k, v in owner.quick.items()) or "—"
                return [Out(tg, t(lang, "quick_usage", items=items)[:4000])]
            if not key or not answer or len(key) > KEY_MAX or len(answer) > ANSWER_MAX:
                return say("quick_bad", key=KEY_MAX, answer=ANSWER_MAX)
            if key not in owner.quick and len(owner.quick) >= QUICK_MAX:
                return say("quick_full", limit=QUICK_MAX)
            owner.quick[key] = answer
            return say("saved")

        if action == "style":
            return [Out(tg, t(lang, "style_prompt"), buttons=[
                [(("✅ " if owner.tone == x else "") + t(lang, "tone_" + x), f"tone:{x}")] for x in TONES])]

        return [Out(tg, self.report_text(owner, lang))]

    def profile_change(self, owner: Owner, lang: str, kind: str, value, quiet: bool = False):
        from app.bot.assistant import Out

        return Out(owner.telegram_id, "" if quiet else t(lang, "profile_done"), profile=(kind, value),
                   profile_connection=owner.connection_id, fail=t(lang, "profile_failed"))

    async def on_photo(self, user: UserRecord, file_id: str) -> list:
        from app.bot.assistant import Out

        lang, tg = user.language_code, user.telegram_id
        kind = self._pending.get(tg, ("", ""))[0]
        if not user.is_banned and kind in ("photo_work", "photo_off"):
            self._pending.pop(tg)
            if not await self.allowed(user, "photo"):
                return self._buy(tg, lang, 2)
            return self.scheduled_photo(user, kind, file_id)
        if user.is_banned or tg not in self._waiting_photo:
            return [Out(tg, t(lang, "use_menu"), menu=lang)]
        self._waiting_photo.discard(tg)
        owner = self.store.owner(tg)
        if not await self.allowed(user, "photo") or not owner.connection_id or "photo" not in owner.rights:
            return [Out(tg, t(lang, "no_right"))]
        return [self.profile_change(owner, lang, "photo", file_id)]

    def _prune(self, now: datetime) -> None:
        """Keep the per-customer dictionaries from growing forever on a long-running bot."""
        from app.bot.assistant import IDLE_PRUNE_SECONDS

        from app.bot.moderation import FLOOD_SECONDS

        for key, hits in list(self._flood.items()):
            if not hits or self._clock() - hits[-1] > FLOOD_SECONDS:
                del self._flood[key]
        cutoff = self._clock() - IDLE_PRUNE_SECONDS
        for key, seen in list(self._seen.items()):
            if seen < cutoff and self._paused.get(key, 0) <= self._clock():
                for table in (self._seen, self._latest, self._paused, self._customer_hits):
                    table.pop(key, None)
        today = f"{now:%Y-%m-%d}"
        self._notified = {mark for mark in self._notified if mark[1].endswith(today)}

    async def tick(self) -> list:
        """Run about once a minute: scheduled bio changes and the evening report."""
        from app.bot.assistant import Out

        outs = []
        now = self.local_now()
        self._prune(now)
        for owner in list(self.store.owners.values()):
            owner.muted_chats = self.live_mutes(owner)  # expired mutes are forgotten
            user = await self.services.users.get_by_telegram_id(owner.telegram_id)
            if user is None or user.is_banned:
                continue
            outs += self.engagement_tick(owner, user.language_code, now)  # digest and alerts: all owners
            if not await self.is_premium(user):
                continue
            lang = user.language_code
            outs += await self.expiry_reminder(user)
            if (await self.allowed(user, "biotime") and owner.connection_id and "bio" in owner.rights
                    and owner.work_start >= 0):
                bio = owner.bio_work if in_work_hours(owner, now) else owner.bio_off
                if bio and bio != owner.bio_applied:
                    owner.bio_applied = bio  # one attempt per switch, so a failure is not repeated every minute
                    outs.append(self.profile_change(owner, lang, "bio", bio, quiet=True))
            if await self.allowed(user, "profile"):
                outs += self.scheduled_profile(owner, lang)
            today = self._today(owner)
            if now.hour >= REPORT_HOUR and owner.report_sent != today and (owner.answered or owner.unanswered):
                owner.report_sent = today
                outs.append(Out(owner.telegram_id, self.report_text(owner, lang)))
        return outs + await self.daily_posts()
