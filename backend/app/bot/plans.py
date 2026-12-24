"""Three paid plans, free trial, promo codes, referrals, ad links and sales reports."""
from __future__ import annotations

import csv
import io
import re
import secrets
from datetime import datetime, timedelta, timezone

from app.bot.texts import t
from app.repositories import UserRecord

# "pro" is the single plan sold before the tiers: it keeps every feature until it expires
RANK = {"free": 0, "start": 1, "plus": 2, "pro": 3, "business": 4}  # business is above the legacy pro plan
SOLD = ("start", "plus", "business")
NAMES = {"free": "Free", "start": "Start", "plus": "Pro", "pro": "Premium", "business": "Business"}
NEEDS = {"name": 2, "bio": 2, "photo": 2, "biotime": 2, "profile": 2, "groups": 3}  # everything else paid: 1
TRIAL_DAYS, REFERRAL_DAYS, REMIND_DAYS = 3, 7, 3
SOURCE = re.compile(r"^[a-z0-9_]{1,24}$")


class PlanFeatures:
    """Mixed into `Assistant`."""

    def price(self, plan: str) -> int:
        defaults = {"start": 75, "plus": self.settings.premium_stars, "business": 400}
        return self.store.growth.get("prices", {}).get(plan) or defaults.get(plan, self.settings.premium_stars)

    async def level(self, user: UserRecord) -> int:
        return RANK.get(await self.services.usage.plan_for(user.id), 0)

    async def allowed(self, user: UserRecord, action: str) -> bool:
        return await self.level(user) >= NEEDS.get(action, 1)

    def plan_buttons(self, lang: str, need: int = 1) -> list:
        return [[(t(lang, "buy_plan", name=NAMES[p], stars=self.price(p)), f"buy:{p}")]
                for p in SOLD if RANK[p] >= need]

    def _buy(self, tg: int, lang: str, need: int = 1) -> list:
        from app.bot.assistant import Out

        return [Out(tg, t(lang, "premium_only"), buttons=self.plan_buttons(lang, need))]

    async def plans_screen(self, user: UserRecord) -> list:
        from app.bot.assistant import Out

        lang, tg = user.language_code, user.telegram_id
        buttons = self.plan_buttons(lang)
        if await self.level(user) == 0 and tg not in self.store.growth.get("trials", []):
            buttons.append([(t(lang, "b_trial", days=TRIAL_DAYS), "tr:")])
        buttons.append([(t(lang, "b_promo"), "pc:")])
        text = t(lang, "plans", current=NAMES[await self.services.usage.plan_for(user.id)],
                 start=self.price("start"), plus=self.price("plus"), business=self.price("business"))
        return [Out(tg, text, buttons=buttons)]

    async def can_take(self, user: UserRecord, plan: str) -> bool:
        """A lower plan must not overwrite a higher one that is still running."""
        return RANK.get(plan, 0) >= await self.level(user)

    async def activate(self, user: UserRecord, plan: str, days: int) -> None:
        """Add `days` of a plan. Time left on a cheaper plan is converted at the price ratio."""
        now = datetime.now(timezone.utc)
        old = await self.services.usage.plan_for(user.id)
        sub = await self.services.usage.subscription(user.id)
        left = sub.expires_at - now if old != "free" and sub and sub.expires_at else timedelta()
        if old != "free" and RANK[plan] > RANK[old]:
            left = left * min(1.0, self.price(old) / self.price(plan))
        elif RANK[plan] < RANK[old]:  # keep the better plan, only extend it
            plan = old
        await self.services.usage.set_plan(user.id, plan, now + left + timedelta(days=days))
        self.flush()  # money-related: written before anything is confirmed to the user

    async def start_trial(self, user: UserRecord) -> list:
        from app.bot.assistant import Out

        lang, tg = user.language_code, user.telegram_id
        used = self.store.growth.setdefault("trials", [])
        if tg in used:
            return [Out(tg, t(lang, "expired"))]
        used.append(tg)  # claimed before any await, so two quick taps cannot both get the trial
        if await self.level(user):
            used.remove(tg)
            return [Out(tg, t(lang, "expired"))]
        await self.activate(user, "plus", TRIAL_DAYS)
        return [Out(tg, t(lang, "plan_on", name=NAMES["plus"], days=TRIAL_DAYS), menu=lang)]

    async def redeem(self, user: UserRecord, raw: str) -> list:
        from app.bot.assistant import Out

        lang, tg = user.language_code, user.telegram_id
        promo = self.store.growth.get("promos", {}).get(raw.strip().upper())
        if not promo or tg in promo["used"] or len(promo["used"]) >= promo["uses"]:
            return [Out(tg, t(lang, "promo_bad"))]
        promo["used"].append(tg)  # claimed before the await, so the use limit cannot be overrun
        if not await self.can_take(user, promo["plan"]):
            promo["used"].remove(tg)
            return [Out(tg, t(lang, "higher_active"))]
        await self.activate(user, promo["plan"], promo["days"])
        return [Out(tg, t(lang, "plan_on", name=NAMES[promo["plan"]], days=promo["days"]), menu=lang)]

    # ------------------------------------------------------------ referrals and ad links
    def arrived(self, tg: int, payload: str) -> None:
        """A brand-new user opened the bot through a link."""
        kind, _, value = payload.partition("_")
        if kind == "ref" and value.isdecimal() and int(value) != tg and int(value) in self.store.owners:
            self.store.growth.setdefault("referrals", {})[str(tg)] = int(value)
        elif kind == "ad" and value in self.store.growth.get("sources", {}):
            self.store.growth["sources"][value].append(tg)

    def invite_screen(self, tg: int, lang: str) -> list:
        from app.bot.assistant import Out

        friends = sum(1 for who in self.store.growth.get("referrals", {}).values() if who == tg)
        return [Out(tg, t(lang, "invite", days=REFERRAL_DAYS, friends=friends,
                          link=f"https://t.me/{self.bot_username}?start=ref_{tg}"))]

    async def reward_referrer(self, buyer_tg: int) -> list:
        """Once per invited friend, on their first purchase."""
        from app.bot.assistant import Out

        paid = self.store.growth.setdefault("rewarded", [])
        inviter = self.store.growth.get("referrals", {}).get(str(buyer_tg))
        if not inviter or buyer_tg in paid:
            return []
        record = await self.services.users.get_by_telegram_id(inviter)
        if record is None or record.is_banned:
            return []
        paid.append(buyer_tg)
        current = await self.services.usage.plan_for(record.id)
        await self.activate(record, "start" if current == "free" else current, REFERRAL_DAYS)
        return [Out(inviter, t(record.language_code, "referral_reward", days=REFERRAL_DAYS))]

    async def expiry_reminder(self, user: UserRecord) -> list:
        from app.bot.assistant import Out

        sub = await self.services.usage.subscription(user.id)
        if not sub or not sub.expires_at or not 0 < (sub.expires_at - self.now()).total_seconds() < REMIND_DAYS * 86400:
            return []
        sent = self.store.growth.setdefault("reminded", {})
        mark = sub.expires_at.isoformat()
        if sent.get(str(user.telegram_id)) == mark:
            return []
        sent[str(user.telegram_id)] = mark
        lang = user.language_code
        return [Out(user.telegram_id, t(lang, "expiring", date=f"{sub.expires_at:%d.%m}"),
                    buttons=self.plan_buttons(lang, await self.level(user)))]

    # ------------------------------------------------------------ admin: sales and marketing
    async def growth_admin(self, tg: int, lang: str, action: str, rest: str) -> list:
        """Only reached from `admin_button`, which has checked that `tg` is an admin."""
        from app.bot.assistant import Out

        b = lambda key, data: (t(lang, key), data)
        back = [[b("b_back", "a:panel")]]
        growth = self.store.growth
        if action == "revenue":
            now = datetime.now(timezone.utc)
            rows = []
            for label, days in (("24h", 1), ("7d", 7), ("30d", 30)):
                paid = [p for p in self.store.payment_log
                        if p.get("stars", 0) > 0 and now - datetime.fromisoformat(p["at"]) < timedelta(days=days)]
                rows.append(f"{label}: {sum(p['stars'] for p in paid)} ⭐ ({len(paid)})")
            return [Out(tg, t(lang, "revenue", rows="\n".join(rows)), buttons=back)]
        if action == "export":
            out = io.StringIO()
            writer = csv.writer(out)
            writer.writerow(["telegram_id", "name", "plan", "connected", "banned"])
            for telegram_id, owner in list(self.store.owners.items()):
                record = await self.services.users.get_by_telegram_id(telegram_id)
                if record:
                    name = record.first_name or ""
                    if name.startswith(("=", "+", "-", "@")):  # not a spreadsheet formula
                        name = "'" + name
                    writer.writerow([telegram_id, name, await self.services.usage.plan_for(record.id),
                                     bool(owner.connection_id), record.is_banned])
            return [Out(tg, t(lang, "export_done"), document=("users.csv", out.getvalue().encode("utf-8-sig")))]
        if action == "prices":
            rows = [[(f"{NAMES[p]}: {self.price(p)} ⭐", f"a:price:{p}")] for p in SOLD]
            return [Out(tg, t(lang, "prices"), buttons=rows + back)]
        if action == "price" and rest in SOLD:
            return self._ask(tg, lang, "price", t(lang, "ask_price", name=NAMES[rest]), data=rest)
        if action == "promo":  # choose plan -> days -> number of uses
            parts = rest.split(":") if rest else []
            if not parts:
                lines = "\n".join(f"{code} — {NAMES[p['plan']]}, {p['days']}d, {len(p['used'])}/{p['uses']}"
                                  for code, p in list(growth.get("promos", {}).items())[-15:]) or "—"
                return [Out(tg, t(lang, "promo_admin", items=lines),
                            buttons=[[(NAMES[p], f"a:promo:{p}") for p in SOLD]] + back)]
            if parts[0] in SOLD and len(parts) == 1:
                return [Out(tg, t(lang, "promo_days"), buttons=[
                    [(f"{d}d", f"a:promo:{parts[0]}:{d}") for d in (7, 30, 90)]] + back)]
            if parts[0] in SOLD and len(parts) == 2 and parts[1] in ("7", "30", "90"):
                return [Out(tg, t(lang, "promo_uses"), buttons=[
                    [(f"×{n}", f"a:promo:{rest}:{n}") for n in (1, 10, 100)]] + back)]
            if len(parts) == 3 and parts[0] in SOLD and parts[1] in ("7", "30", "90") and parts[2] in ("1", "10", "100"):
                code = secrets.token_hex(4).upper()
                growth.setdefault("promos", {})[code] = {"plan": parts[0], "days": int(parts[1]),
                                                         "uses": int(parts[2]), "used": []}
                return [Out(tg, t(lang, "promo_made", code=code, name=NAMES[parts[0]], days=parts[1], uses=parts[2]),
                            buttons=back)]
        if action == "ads":
            rows = []
            for name, ids in growth.get("sources", {}).items():
                connected = sum(1 for i in ids if i in self.store.owners and self.store.owners[i].connection_id)
                bought = len({p["telegram_id"] for p in self.store.payment_log
                              if p.get("stars", 0) > 0 and p["telegram_id"] in ids})
                rows.append(t(lang, "ad_row", name=name, joined=len(ids), connected=connected, bought=bought,
                              link=f"https://t.me/{self.bot_username}?start=ad_{name}"))
            return [Out(tg, t(lang, "ads", items="\n\n".join(rows) or "—")[:4000],
                        buttons=[[b("b_new_ad", "a:newad")]] + back)]
        if action == "newad":
            return self._ask(tg, lang, "ad", t(lang, "ask_ad"))
        return self.admin_panel(tg, lang)

    def growth_input(self, tg: int, lang: str, kind: str, data: str, text: str) -> list:
        """Values typed by an admin (the caller has checked the admin id)."""
        from app.bot.assistant import Out

        back = [[(t(lang, "b_back"), "a:panel")]]
        if kind == "price":
            if not text.isdecimal() or not 1 <= int(text) <= 10000:
                return self._ask(tg, lang, "price", t(lang, "ask_price", name=NAMES[data]), data=data)
            self.store.growth.setdefault("prices", {})[data] = int(text)
            return [Out(tg, t(lang, "saved"), buttons=back)]
        name = text.strip().lower()
        if not SOURCE.match(name):
            return self._ask(tg, lang, "ad", t(lang, "ask_ad"))
        self.store.growth.setdefault("sources", {}).setdefault(name, [])
        return [Out(tg, t(lang, "ad_made", link=f"https://t.me/{self.bot_username}?start=ad_{name}"), buttons=back)]
