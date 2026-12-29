"""Button screens: every owner and admin function works without typing commands."""
from __future__ import annotations

import hashlib
from datetime import timezone

from app.bot import news, subscribe
from app.bot.guide import GUIDE
from app.bot.more import BROADCAST_MAX
from app.bot.plans import NAMES, NEEDS, SOLD
from app.bot.premium import BIO_MAX, KEY_MAX, QUICK_MAX
from app.bot.texts import t
from app.bot.ui_texts import ADMIN_LABEL  # noqa: F401  (re-exported)
from app.repositories import UserRecord

INFO_LIMITS = {"free": 1500, "start": 4000, "plus": 8000, "pro": 8000, "business": 16000}
PREMIUM_PANELS = ("profile", "hours", "quick", "biotime", "name", "bio", "groups")
HOUR_PRESETS = ("09:00-18:00", "08:00-17:00", "10:00-20:00")


def _key_id(key: str) -> str:
    return hashlib.sha1(key.encode()).hexdigest()[:12]


class ButtonUI:
    """Mixed into `Assistant`."""

    def reset_waiting(self, tg: int) -> None:
        self._waiting_info.discard(tg)
        self._waiting_photo.discard(tg)
        self._waiting_feedback.discard(tg)
        self._waiting_faq.pop(tg, None)
        self._pending.pop(tg, None)
        self._broadcast.pop(tg, None)
        self.store.owner(tg).setup_step = -1

    def _ask(self, tg: int, lang: str, kind: str, prompt: str, extra: list | None = None, data: str = "") -> list:
        from app.bot.assistant import Out

        self.reset_waiting(tg)
        self._pending[tg] = (kind, data)
        return [Out(tg, prompt, buttons=(extra or []) + [[(t(lang, "b_cancel"), "x:")]])]

    async def panel(self, user: UserRecord, action: str) -> list:
        from app.bot.assistant import Out

        lang, tg = user.language_code, user.telegram_id
        owner = self.store.owner(tg)
        if not await self.allowed(user, action):
            return self._buy(tg, lang, NEEDS.get(action, 1))
        b = lambda key, data: (t(lang, key), data)
        if action == "profile":
            return self.profile_menu(tg, lang)
        if action in ("name", "bio"):
            if not owner.connection_id or action not in owner.rights:
                return [Out(tg, t(lang, "no_right"))]
            if action == "name":
                return self._ask(tg, lang, "name", t(lang, "ask_name"))
            return self._ask(tg, lang, "bio", t(lang, "ask_bio", limit=BIO_MAX), [[b("b_clear", "p:bioclear")]])
        if action == "biotime":
            return [Out(tg, t(lang, "biotime_panel", work=owner.bio_work or "—", off=owner.bio_off or "—"), buttons=[
                [b("b_bio_work", "bt:work"), b("b_bio_off", "bt:off")], [b("b_stop", "bt:stop"), b("b_hours", "p:hours")],
                [b("b_back", "p:profile")]])]
        if action == "hours":
            current = "—" if owner.work_start < 0 else "{:02d}:{:02d}-{:02d}:{:02d}".format(
                *divmod(owner.work_start, 60), *divmod(owner.work_end, 60))
            rows = [[(preset, f"hours:{preset}")] for preset in HOUR_PRESETS]
            rows.append([b("b_custom", "hours:custom"), b("b_stop", "hours:off")])
            return [Out(tg, t(lang, "hours_panel", current=current), buttons=rows)]
        if action == "quick":
            rows = [[("🗑 " + key[:40], f"qd:{_key_id(key)}")] for key in owner.quick]
            rows.append([b("b_add", "qa:")])
            items = "\n".join(f"• {k} → {v[:60]}" for k, v in owner.quick.items()) or "—"
            return [Out(tg, t(lang, "quick_panel", items=items)[:4000], buttons=rows)]
        return self.groups_panel(tg, lang)

    async def pending_text(self, user: UserRecord, text: str) -> list:
        """The owner typed the value a button asked for."""
        from app.bot.assistant import Out

        lang, tg = user.language_code, user.telegram_id
        kind, data = self._pending.pop(tg)
        if kind in ("photo_work", "photo_off"):  # words instead of the photo: keep waiting for it
            self._pending[tg] = (kind, data)
            return [Out(tg, t(lang, "send_photo"), buttons=[[(t(lang, "b_cancel"), "x:")]])]
        if kind == "edit_draft":  # the owner rewrote a draft before sending it
            draft = self.store.drafts.get(data)
            if draft is None or draft.owner_id != tg:
                return [Out(tg, t(lang, "expired"))]
            draft.text = text[:1000]
            return [Out(tg, t(lang, "draft", who=draft.who, message=draft.question, reply=draft.text),
                        buttons=self.draft_buttons(lang, data))]
        if kind == "answer_q":  # the owner answers a waiting customer question from the bot
            owner = self.store.owner(tg)
            question = next((q for q in owner.questions if q["id"] == data), None)
            if question is None:
                return [Out(tg, t(lang, "expired"))]
            status, message = self.answer_question(tg, data, text)
            if status != "ok":
                return [Out(tg, t(lang, status))]
            return [message, Out(tg, t(lang, "answer_sent"), menu=lang, confirm=True)]
        if kind == "news":
            if tg not in self.settings.admin_telegram_ids:
                return [Out(tg, t(lang, "expired"))]
            return news.draft_received(self, tg, lang, "text", "", text, [])
        if kind == "sub_add":
            if tg not in self.settings.admin_telegram_ids:
                return [Out(tg, t(lang, "expired"))]
            ref = subscribe.parse_ref(text)
            if ref is None:
                self._pending[tg] = (kind, "")
                return [Out(tg, subscribe.s(lang, "ask"), buttons=[[(t(lang, "b_cancel"), "x:")]])]
            return [Out(tg, "", mod=("require", ref), actor=tg)]
        if kind == "admin_id":
            return await self.admin_card(tg, lang, text)
        if kind in ("broadcast", "message"):
            if tg not in self.settings.admin_telegram_ids:
                return [Out(tg, t(lang, "expired"))]
            body = text[:BROADCAST_MAX]
            if kind == "message":
                return [Out(tg, t(lang, "sent_count", sent="{sent}", total="{total}"), broadcast=([int(data)], t(lang, "from_admin", body=body)))]
            self._broadcast[tg] = body
            return [Out(tg, t(lang, "confirm_broadcast", count=len(await self.recipients()), body=body), buttons=[
                [(t(lang, "b_send_all"), "a:send"), (t(lang, "b_cancel"), "x:")]])]
        if kind == "test":
            return await self.try_reply(user, text)
        if kind in ("price", "ad"):
            if tg not in self.settings.admin_telegram_ids:
                return [Out(tg, t(lang, "expired"))]
            return self.growth_input(tg, lang, kind, data, text.strip())
        if kind in ("username", "preset", "rotate", "name_work", "name_off", "group"):
            if not await self.allowed(user, "groups" if kind == "group" else "profile"):
                return self._buy(tg, lang, 3 if kind == "group" else 2)
            if kind == "group":
                return self.group_input(user, data, text)
            return self.profile_input(user, kind, text)
        if kind == "promo":
            return await self.redeem(user, text)
        if kind == "append":
            owner = self.store.owner(tg)
            limit = INFO_LIMITS[await self.services.usage.plan_for(user.id)]
            combined = (owner.info + "\n" + text).strip()
            if len(combined) > limit:
                return [Out(tg, t(lang, "info_length", limit=limit))]
            owner.info = combined
            return [Out(tg, t(lang, "info_saved"), buttons=[[(t(lang, "b_append"), "add:")]])]
        if not await self.is_premium(user):
            return self._buy(tg, lang)
        if kind == "quick_key":
            key = text.casefold().strip()
            if not key or len(key) > KEY_MAX or "=" in key:
                return self._ask(tg, lang, "quick_key", t(lang, "ask_key", limit=KEY_MAX))
            return self._ask(tg, lang, "quick_value", t(lang, "ask_answer"), data=key)
        owner = self.store.owner(tg)
        if kind == "quick_value":
            outs = await self.premium_command(user, "quick", f"{data} = {text}")
        elif kind in ("work", "off"):
            outs = await self.premium_command(user, "biotime", f"{kind} {text}")
        else:  # name, bio, hours
            outs = await self.premium_command(user, kind, text)
        # a rejected value: keep waiting for a better one
        rejected = {t(lang, "name_usage"), t(lang, "bio_usage", limit=BIO_MAX), t(lang, "hours_usage"),
                    t(lang, "biotime_usage", limit=BIO_MAX)}
        if outs and outs[0].text in rejected:
            self._pending[tg] = (kind, data)
        return outs or [Out(tg, t(lang, "saved"))]

    async def ui_button(self, user: UserRecord, prefix: str, value: str) -> list | None:
        """Handle a callback of these screens; None if it is not one of them."""
        from app.bot.assistant import Out

        lang, tg = user.language_code, user.telegram_id
        if prefix == "x":
            self.reset_waiting(tg)
            return [Out(tg, t(lang, "cancelled"), menu=lang)]
        if prefix == "skip":
            owner = self.store.owner(tg)
            return await self._setup_answer(user, owner, "-") if owner.setup_step >= 0 else [Out(tg, t(lang, "expired"))]
        if prefix == "a":
            return await self.admin_button(user, value)
        if prefix == "gd":
            return self.guide_screen(tg, lang, value)
        if prefix == "tr":
            return await self.start_trial(user)
        if prefix == "pc":
            return self._ask(tg, lang, "promo", t(lang, "ask_promo"))
        if prefix == "add":
            return self._ask(tg, lang, "append", t(lang, "ask_append"))
        if prefix == "buy":  # a button from before the tiers
            return await self.plans_screen(user)
        if prefix == "try":
            return self._ask(tg, lang, "test", t(lang, "ask_test"))
        if prefix == "pz":
            return self.set_pause(tg, lang, value)
        if prefix == "pv":  # what is stored, and erasing it (two presses)
            if value == "yes":
                self.erase_customer_data(tg)
                return [Out(tg, t(lang, "erased"), menu=lang)]
            if value == "ask":
                return [Out(tg, t(lang, "confirm_erase"), buttons=[
                    [(t(lang, "b_yes_delete"), "pv:yes"), (t(lang, "b_cancel"), "x:")]])]
            return [Out(tg, t(lang, "privacy_text"), buttons=[[(t(lang, "b_erase"), "pv:ask")]])]
        if prefix == "ci":
            owner = self.store.owner(tg)
            if value == "yes":
                self.reset_waiting(tg)
                owner.info = ""
                return [Out(tg, t(lang, "cleared"), menu=lang)]
            return [Out(tg, t(lang, "confirm_clear"), buttons=[
                [(t(lang, "b_yes_delete"), "ci:yes"), (t(lang, "b_cancel"), "x:")]])]
        if prefix == "aiq":  # AI draft for a repeated question the knowledge base cannot answer
            return await self.gap_ai_draft(tg, lang, value)
        if prefix == "aiok":
            limit = INFO_LIMITS[await self.services.usage.plan_for(user.id)]
            return self.gap_ai_accept(tg, lang, value, limit)
        if prefix == "aino":
            return self.gap_ai_reject(tg, lang, value)
        if prefix == "tpl":  # ready-made knowledge template, available to every owner
            return self.template_callback(tg, lang, value)
        if prefix == "sp":  # business profile chosen from the profile panel
            return self.profile_pick(tg, lang, value)
        if prefix == "gt":  # greeting for new customers switched on or off
            return self.greet_toggle(tg, lang)
        if prefix not in ("p", "bt", "hours", "qa", "qd", "g", "pf"):
            return None
        need = {"g": "groups", "bt": "biotime", "pf": "profile"}.get(prefix, value if prefix == "p" else prefix)
        need = "bio" if need == "bioclear" else need
        if not await self.allowed(user, need):
            return self._buy(tg, lang, NEEDS.get(need, 1))
        self.reset_waiting(tg)
        owner = self.store.owner(tg)
        if prefix == "p":
            if value == "photo":
                return await self.premium_command(user, "photo", "")
            if value == "bioclear":
                return await self.premium_command(user, "bio", "-")
            if value in PREMIUM_PANELS:
                return await self.panel(user, value)
        if prefix == "bt":
            if value == "stop":
                return await self.premium_command(user, "biotime", "stop")
            if value in ("work", "off"):
                return self._ask(tg, lang, value, t(lang, "ask_bio", limit=BIO_MAX))
        if prefix == "hours":
            if value == "custom":
                return self._ask(tg, lang, "hours", t(lang, "hours_usage"))
            return await self.premium_command(user, "hours", value)
        if prefix == "qa":
            if len(owner.quick) >= QUICK_MAX:
                return [Out(tg, t(lang, "quick_full", limit=QUICK_MAX))]
            return self._ask(tg, lang, "quick_key", t(lang, "ask_key", limit=KEY_MAX))
        if prefix == "qd":
            key = next((k for k in owner.quick if _key_id(k) == value), None)
            if key is None:
                return [Out(tg, t(lang, "expired"))]
            del owner.quick[key]
            return await self.panel(user, "quick")
        if prefix == "g":
            return self.group_action(tg, lang, value)
        if prefix == "pf":
            return await self.profile_button(user, value)
        return [Out(tg, t(lang, "expired"))]

    def guide_screen(self, tg: int, lang: str, chapter: str) -> list:
        from app.bot.assistant import Out

        chapters = [c for c in GUIDE if c != "start"]
        if chapter not in GUIDE:
            rows = [[(GUIDE[c][lang][0], f"gd:{c}")] for c in ["start"] + chapters]
            return [Out(tg, t(lang, "guide"), buttons=rows)]
        title, body = GUIDE[chapter][lang]
        return [Out(tg, f"{title}\n\n{body}", buttons=[[(t(lang, "b_back"), "gd:")]])]

    # ------------------------------------------------------------ admin panel
    def admin_panel(self, tg: int, lang: str) -> list:
        from app.bot.assistant import Out
        from app.bot.engagement import _s

        b = lambda key, data: (t(lang, key), data)
        return [Out(tg, t(lang, "admin_panel"), buttons=[
            [b("b_stats", "a:stats"), b("b_users", "a:users")],
            [(_s(lang)["btn_active"], "a:active")],
            [b("b_premium_list", "a:premium"), b("b_banned_list", "a:banned")],
            [b("b_feedbacks", "a:feedbacks"), b("b_payments", "a:payments")],
            [b("b_broadcast", "a:broadcast"), b("b_find", "a:find")],
            [b("b_revenue", "a:revenue"), b("b_prices", "a:prices")],
            [b("b_promos", "a:promo"), b("b_ads", "a:ads")], [b("b_export", "a:export")],
            [(news.s(lang, "button"), "a:news")],
            [(subscribe.s(lang, "panel", count=len(subscribe.required(self.store)),
                          limit=subscribe.MAX_CHATS).split("\n")[0], "a:subs")]])]

    async def admin_card(self, tg: int, lang: str, raw: str) -> list:
        from app.bot.assistant import Out
        from app.bot.engagement import _s  # noqa: F401  (labels used by the card's buttons)

        if tg not in self.settings.admin_telegram_ids:
            return [Out(tg, t(lang, "expired"))]
        record = await self.services.users.get_by_telegram_id(int(raw)) if raw.strip().isdecimal() else None
        if record is None:
            return [Out(tg, t(lang, "user_missing"), buttons=[[(t(lang, "b_back"), "a:panel")]])]
        target = record.telegram_id
        sub = await self.services.usage.subscription(record.id)
        plan = await self.services.usage.plan_for(record.id)
        until = f"{sub.expires_at.astimezone(timezone.utc):%Y-%m-%d}" if plan != "free" and sub and sub.expires_at else "—"
        ban = ("b_unban", f"a:unban:{target}") if record.is_banned else ("b_ban", f"a:ban:{target}")
        b = lambda key, data: (t(lang, key), data)
        return [Out(tg, t(lang, "user_card", id=target, name=record.first_name or "?", plan=NAMES[plan], until=until,
                          banned=t(lang, "yes" if record.is_banned else "no")) + "\n" + self.last_seen_text(
                              self.store.owners.get(target), lang), buttons=[
            [(f"+30d {NAMES[p]}", f"a:grant:{target}:30:{p}") for p in SOLD],
            [b("b_revoke", f"a:revoke:{target}"), b(*ban)], [b("b_message", f"a:msg:{target}")],
            [b("b_back", "a:users")]])]

    async def admin_button(self, user: UserRecord, value: str) -> list:
        from app.bot.assistant import Out

        lang, tg = user.language_code, user.telegram_id
        if tg not in self.settings.admin_telegram_ids:  # checked on every press, not only on opening
            return [Out(tg, t(lang, "expired"))]
        action, _, rest = value.partition(":")
        draft = self._broadcast.pop(tg, None)
        self.reset_waiting(tg)
        back = [[(t(lang, "b_back"), "a:panel")]]
        if action in ("revenue", "export", "prices", "price", "promo", "ads", "newad"):
            return await self.growth_admin(tg, lang, action, rest)
        if action == "news":
            self._news_draft.pop(tg, None)
            return news.panel(self, tg, lang)
        if action.startswith("news_"):
            return await news.admin(self, tg, lang, action, rest)
        if action == "subs":
            return subscribe.panel(self, tg, lang)
        if action == "subs_add":
            return self._ask(tg, lang, "sub_add", subscribe.s(lang, "ask"))
        if action == "subs_del":
            subscribe.remove(self, rest)
            return subscribe.panel(self, tg, lang)
        if action == "subs_ref" and rest.lstrip("-").isdecimal():
            return [Out(tg, "", mod=("require", int(rest)), actor=tg)]
        if action == "send":
            if draft is None:  # already sent or cancelled: a second press must not repeat it
                return [Out(tg, t(lang, "expired"))]
            return [Out(tg, t(lang, "sent_count", sent="{sent}", total="{total}"), broadcast=(await self.recipients(), "📣 " + draft))]
        if action == "broadcast":
            return self._ask(tg, lang, "broadcast", t(lang, "ask_broadcast", limit=BROADCAST_MAX))
        if action in ("premium", "banned"):
            return await self.admin_list(tg, lang, action)
        if action == "msg" and rest.isdecimal():
            return self._ask(tg, lang, "message", t(lang, "ask_message", id=rest), data=rest)
        if action == "panel":
            return self.admin_panel(tg, lang)
        if action == "find":
            return self._ask(tg, lang, "admin_id", t(lang, "ask_id"))
        if action == "users":
            return await self.users_page(tg, lang, int(rest) if rest.isdecimal() else 0)
        if action == "active":
            return await self.active_page(tg, lang)
        if action == "u":
            return await self.admin_card(tg, lang, rest)
        if action in ("stats", "feedbacks", "payments"):
            outs = await self._admin(user, action, "")
            outs[0].buttons = back
            if action == "feedbacks":  # answer the authors of the latest feedback
                authors = {f["telegram_id"]: f["name"] for f in self.store.feedback[-10:]}
                outs[0].buttons = [[("↩️ " + (name or str(i))[:40], f"a:msg:{i}")] for i, name in authors.items()] + back
            return outs
        if action in ("grant", "revoke", "ban", "unban"):
            target = rest.split(":")[0]
            outs = await self._admin(user, action, rest.replace(":", " "))
            return outs + await self.admin_card(tg, lang, target)
        return self.admin_panel(tg, lang)
