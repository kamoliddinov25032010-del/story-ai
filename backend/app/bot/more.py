"""Owner tools (try the bot, pause it, weekly results, clear info) and admin messaging."""
from __future__ import annotations

import logging
from datetime import timedelta

from app.bot import profiles
from app.bot.premium import quick_answer
from app.bot.texts import PLAN_NAMES, t
from app.errors import QuotaExceeded
from app.repositories import UserRecord

log = logging.getLogger("storyai.more")
BROADCAST_MAX = 3000


class MoreFeatures:
    """Mixed into `Assistant`."""

    def is_paused(self, owner) -> bool:
        return owner.paused_until > self.now().timestamp()

    def pause_panel(self, tg: int, lang: str) -> list:
        from app.bot.assistant import Out

        owner = self.store.owner(tg)
        rows = [[(t(lang, "b_1h"), "pz:1"), (t(lang, "b_3h"), "pz:3")], [(t(lang, "b_today"), "pz:day")]]
        state = t(lang, "pause_off")
        if self.is_paused(owner):
            until = self.local_now() + timedelta(seconds=owner.paused_until - self.now().timestamp())
            state = t(lang, "pause_on", until=f"{until:%d.%m %H:%M}")
            rows.append([(t(lang, "b_resume"), "pz:0")])
        return [Out(tg, state, buttons=rows)]

    def set_pause(self, tg: int, lang: str, value: str) -> list:
        owner = self.store.owner(tg)
        now = self.local_now()
        if value == "day":
            midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
            seconds = (midnight - now).total_seconds()
        else:
            seconds = {"0": 0, "1": 3600, "3": 3 * 3600}.get(value, 0)
        owner.paused_until = self.now().timestamp() + seconds if seconds else 0
        return self.pause_panel(tg, lang)

    def week_text(self, tg: int, lang: str) -> str:
        owner = self.store.owner(tg)
        self._today(owner)
        today = self.local_now().date()
        counts = {**owner.days, owner.stats_day: owner.answered}
        rows, total = [], 0
        for back in range(6, -1, -1):
            day = today - timedelta(days=back)
            count = counts.get(day.isoformat(), 0)
            total += count
            rows.append(f"{day:%d.%m}  {'▇' * min(count, 15)} {count}")
        return t(lang, "week", rows="\n".join(rows), total=total)

    async def try_reply(self, user: UserRecord, question: str) -> list:
        """What a customer would get, shown only to the owner."""
        from app.bot.assistant import MESSAGE_MAX, Out

        lang, tg = user.language_code, user.telegram_id
        owner = self.store.owner(tg)
        again = [[(t(lang, "b_try_again"), "try:")]]
        premium = await self.is_premium(user)
        question = question.strip()[:MESSAGE_MAX]
        ready = quick_answer(owner, question) if premium else ""
        if ready:
            return [Out(tg, t(lang, "test_reply", reply=ready), buttons=again)]
        if not owner.info:
            return [Out(tg, t(lang, "test_no_info"), menu=lang)]
        try:
            await self.services.usage.consume(user.id, "reply")
        except QuotaExceeded:
            return [Out(tg, t(lang, "quota"))]
        try:
            result = (await self.services.ai.generate_reply(
                owner.info, [], question, owner.tone if premium else "normal", kind=profiles.kind_of(owner))).data
        except Exception:
            await self.services.usage.refund(user.id, "reply")
            log.exception("test reply failed owner=%s", tg)
            return [Out(tg, t(lang, "ai_down"))]
        reply = self._clean(result.reply or "", question, owner.info) if result.can_answer else None
        if not reply:
            return [Out(tg, t(lang, "test_unknown"), buttons=again)]
        return [Out(tg, t(lang, "test_reply", reply=reply), buttons=again)]

    # ------------------------------------------------------------ admin messaging
    async def recipients(self) -> list[int]:
        """Real users only: people who connected a business account, filled in their info or have a group."""
        groups = {g.owner_id for g in self.store.groups.values()}
        ids = []
        for telegram_id, owner in list(self.store.owners.items()):
            if not (owner.connection_id or owner.info or telegram_id in groups):
                continue  # someone who only pressed a button once is not a broadcast target
            record = await self.services.users.get_by_telegram_id(telegram_id)
            if record and not record.is_banned:
                ids.append(telegram_id)
        return ids

    async def admin_list(self, tg: int, lang: str, kind: str) -> list:
        from app.bot.assistant import Out

        rows = []
        for telegram_id in list(self.store.owners):
            record = await self.services.users.get_by_telegram_id(telegram_id)
            if record is None:
                continue
            if kind == "banned":
                if not record.is_banned:
                    continue
                label = f"{record.first_name or '?'} · {telegram_id}"
            else:
                if await self.services.usage.plan_for(record.id) == "free":
                    continue
                sub = await self.services.usage.subscription(record.id)
                until = f"{sub.expires_at:%d.%m}" if sub and sub.expires_at else "∞"
                label = f"{record.first_name or '?'} · {PLAN_NAMES[await self.services.usage.plan_for(record.id)]} · {until}"
            rows.append([(label[:50], f"a:u:{telegram_id}")])
        title = t(lang, "list_" + kind, count=len(rows))
        return [Out(tg, title, buttons=rows[-30:] + [[(t(lang, "b_back"), "a:panel")]])]
