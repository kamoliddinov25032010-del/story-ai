"""Pro: templates, rotating bios, name and photo that follow work hours, username."""
from __future__ import annotations

import hashlib
import re

from app.bot.premium import BIO_MAX, NAME_MAX, in_work_hours
from app.bot.texts import t
from app.repositories import UserRecord

USERNAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]{4,31}$")
PRESET_MAX, ROTATE_MAX = 6, 10
ROTATE_HOURS = (1, 3, 6, 24)


def _id(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()[:10]


class ProfileFeatures:
    """Mixed into `Assistant`."""

    def profile_menu(self, tg: int, lang: str) -> list:
        from app.bot.assistant import Out

        b = lambda key, data: (t(lang, key), data)
        return [Out(tg, t(lang, "profile_panel"), buttons=[
            [b("b_name", "p:name"), b("b_bio", "p:bio")],
            [b("b_photo", "p:photo"), b("b_photo_remove", "pf:nophoto")],
            [b("b_username", "pf:username")],
            [b("b_presets", "pf:presets"), b("b_rotate", "pf:rotate")],
            [b("b_biotime", "p:biotime")], [b("b_nametime", "pf:nametime"), b("b_phototime", "pf:phototime")]])]

    async def profile_button(self, user: UserRecord, value: str) -> list:
        """The caller has checked the plan."""
        from app.bot.assistant import Out

        lang, tg = user.language_code, user.telegram_id
        owner = self.store.owner(tg)
        b = lambda key, data: (t(lang, key), data)
        back = [b("b_back", "p:profile")]
        action, _, arg = value.partition(":")
        need = {"nophoto": "photo", "username": "username", "phototime": "photo", "nametime": "name",
                "rotate": "bio"}.get(action)
        if need and (not owner.connection_id or need not in owner.rights):
            return [Out(tg, t(lang, "no_right"), buttons=[back])]

        if action == "nophoto":
            if arg != "yes":
                return [Out(tg, t(lang, "confirm_nophoto"), buttons=[[b("b_yes_delete", "pf:nophoto:yes")], back])]
            return [self.profile_change(owner, lang, "photo_remove", "")]
        if action == "username":
            return self._ask(tg, lang, "username", t(lang, "ask_username"))

        if action == "presets":
            rows = [[("▶️ " + name, f"pf:use:{_id(name)}"), ("🗑", f"pf:del:{_id(name)}")] for name in owner.presets]
            return [Out(tg, t(lang, "presets_panel"), buttons=rows + [[b("b_add_preset", "pf:new")], back])]
        if action == "new":
            if len(owner.presets) >= PRESET_MAX:
                return [Out(tg, t(lang, "list_full", limit=PRESET_MAX), buttons=[back])]
            return self._ask(tg, lang, "preset", t(lang, "ask_preset"))
        if action in ("use", "del"):
            name = next((n for n in owner.presets if _id(n) == arg), None)
            if name is None:
                return [Out(tg, t(lang, "expired"))]
            if action == "del":
                del owner.presets[name]
                return await self.profile_button(user, "presets")
            preset = owner.presets[name]
            owner.rotate_hours = 0  # a template picked by hand stops the automatic changes
            owner.bio_work = owner.bio_off = owner.name_work = owner.name_off = ""
            outs = []
            if "name" in owner.rights:
                outs.append(self.profile_change(owner, lang, "name", (preset["first"], preset["last"]), quiet=True))
            if "bio" in owner.rights:
                outs.append(self.profile_change(owner, lang, "bio", preset["bio"], quiet=True))
            return outs + [Out(tg, t(lang, "preset_used" if outs else "no_right", name=name))]

        if action == "rotate":
            if arg == "add":
                if len(owner.rotate_bios) >= ROTATE_MAX:
                    return [Out(tg, t(lang, "list_full", limit=ROTATE_MAX), buttons=[back])]
                return self._ask(tg, lang, "rotate", t(lang, "ask_bio", limit=BIO_MAX))
            if arg == "clear":
                owner.rotate_bios, owner.rotate_hours = [], 0
            elif arg == "off":
                owner.rotate_hours = 0
            elif arg.isdecimal() and int(arg) in ROTATE_HOURS and owner.rotate_bios:
                owner.rotate_hours, owner.rotate_at = int(arg), 0
                owner.bio_work = owner.bio_off = ""  # one bio automation at a time
            items = "\n".join(f"{i}. {bio}" for i, bio in enumerate(owner.rotate_bios, 1)) or "—"
            state = t(lang, "every_hours", hours=owner.rotate_hours) if owner.rotate_hours else t(lang, "gm_off")
            return [Out(tg, t(lang, "rotate_panel", items=items, state=state), buttons=[
                [b("b_add", "pf:rotate:add"), b("b_clear_list", "pf:rotate:clear")],
                [(f"{h}h", f"pf:rotate:{h}") for h in ROTATE_HOURS], [b("b_stop", "pf:rotate:off")], back])]

        if action == "nametime":
            if arg in ("work", "off"):
                return self._ask(tg, lang, "name_" + arg, t(lang, "ask_name"))
            if arg == "stop":
                owner.name_work = owner.name_off = owner.name_applied = ""
            return [Out(tg, t(lang, "nametime_panel", work=owner.name_work.replace("|", " ") or "—",
                              off=owner.name_off.replace("|", " ") or "—"), buttons=[
                [b("b_at_work", "pf:nametime:work"), b("b_after_work", "pf:nametime:off")],
                [b("b_stop", "pf:nametime:stop"), b("b_hours", "p:hours")], back])]

        if action == "phototime":
            if arg in ("work", "off"):
                self._pending[tg] = ("photo_" + arg, "")
                return [Out(tg, t(lang, "send_photo"), buttons=[[b("b_cancel", "x:")]])]
            if arg == "stop":
                owner.photo_work = owner.photo_off = owner.photo_applied = ""
            yes, no = t(lang, "yes"), t(lang, "no")
            return [Out(tg, t(lang, "phototime_panel", work=yes if owner.photo_work else no,
                              off=yes if owner.photo_off else no), buttons=[
                [b("b_at_work", "pf:phototime:work"), b("b_after_work", "pf:phototime:off")],
                [b("b_stop", "pf:phototime:stop"), b("b_hours", "p:hours")], back])]
        return self.profile_menu(tg, lang)

    def profile_input(self, user: UserRecord, kind: str, text: str) -> list:
        from app.bot.assistant import Out

        lang, tg = user.language_code, user.telegram_id
        owner = self.store.owner(tg)
        back = [[(t(lang, "b_back"), "p:profile")]]
        text = text.strip()

        def again(key: str, **kw) -> list:
            self._pending[tg] = (kind, "")
            return [Out(tg, t(lang, key, **kw), buttons=[[(t(lang, "b_cancel"), "x:")]])]

        if kind == "username":
            name = text.lstrip("@")
            if not USERNAME.match(name):
                return again("ask_username")
            return [self.profile_change(owner, lang, "username", name)]
        if kind == "preset":
            parts = [p.strip() for p in text.split("|")]
            if len(parts) != 4 or not parts[0] or not parts[1] or len(parts[0]) > 24 \
                    or max(len(parts[1]), len(parts[2])) > NAME_MAX or len(parts[3]) > BIO_MAX:
                return again("ask_preset")
            owner.presets[parts[0]] = {"first": parts[1], "last": parts[2], "bio": parts[3]}
            return [Out(tg, t(lang, "saved"), buttons=back)]
        if kind == "rotate":
            if not text or len(text) > BIO_MAX:
                return again("bio_usage", limit=BIO_MAX)
            owner.rotate_bios.append(text)
            return [Out(tg, t(lang, "saved"), buttons=[[(t(lang, "b_back"), "pf:rotate")]])]
        first, _, last = (p.strip() for p in text.partition("|"))
        if not first or max(len(first), len(last)) > NAME_MAX:
            return again("name_usage")
        setattr(owner, kind, f"{first}|{last}")  # name_work or name_off
        owner.name_applied = ""
        return [Out(tg, t(lang, "saved" if owner.work_start >= 0 else "needs_hours"),
                    buttons=[[(t(lang, "b_back"), "pf:nametime")]])]

    def scheduled_photo(self, user: UserRecord, kind: str, file_id: str) -> list:
        from app.bot.assistant import Out

        lang, tg = user.language_code, user.telegram_id
        owner = self.store.owner(tg)
        setattr(owner, kind, file_id)  # photo_work or photo_off
        owner.photo_applied = ""
        return [Out(tg, t(lang, "saved" if owner.work_start >= 0 else "needs_hours"),
                    buttons=[[(t(lang, "b_back"), "pf:phototime")]])]

    def scheduled_profile(self, owner, lang: str) -> list:
        """Changes that are due now. Each one is attempted once per switch."""
        outs = []
        if not owner.connection_id:
            return outs
        now = self.local_now()
        stamp = self.now().timestamp()
        if "bio" in owner.rights and owner.rotate_hours and owner.rotate_bios:
            if stamp >= owner.rotate_at:
                owner.rotate_at = stamp + owner.rotate_hours * 3600
                owner.rotate_index = (owner.rotate_index + 1) % len(owner.rotate_bios)
                outs.append(self.profile_change(owner, lang, "bio", owner.rotate_bios[owner.rotate_index], quiet=True))
        if owner.work_start < 0:
            return outs
        working = in_work_hours(owner, now)
        name = owner.name_work if working else owner.name_off
        if "name" in owner.rights and name and name != owner.name_applied:
            owner.name_applied = name
            first, _, last = name.partition("|")
            outs.append(self.profile_change(owner, lang, "name", (first, last), quiet=True))
        photo = owner.photo_work if working else owner.photo_off
        if "photo" in owner.rights and photo and photo != owner.photo_applied:
            owner.photo_applied = photo
            outs.append(self.profile_change(owner, lang, "photo", photo, quiet=True))
        return outs
