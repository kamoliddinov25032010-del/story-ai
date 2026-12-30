"""Mini App routes that need Telegram or the AI: the plan screen, buying, trial, promo code, reply test.

These are coroutines and run on the bot's event loop. The HTTP thread calls `AccountApi.handle`
through `run`, so they must never be reached from inside the loop itself.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Awaitable, Callable

from app.bot.plans import NAMES, RANK, SOLD, TRIAL_DAYS
from app.bot.texts import t
from app.bot.ui import INFO_LIMITS
from app.usage import DEFAULT_LIMITS

log = logging.getLogger("storyai.miniapp")
QUESTION_MAX = 500
PREMIUM_DAYS = 30
PAYLOAD = "sub:"  # the same invoice payload the bot's own buy button uses
ERRORS = {"no_info": (409, "Avval bilim bazasini to'ldiring"), "quota": (429, "Bugungi javob limiti tugadi"),
          "ai_down": (502, "AI hozir javob bermadi. Birozdan keyin urinib ko'ring.")}
WHY = {"unknown": "Bilim bazasida bu savolga yetarli ma'lumot yo'q.",
       "facts": "Javobda bilim bazasida yo'q raqam, vaqt, havola yoki va'da bor edi.",
       "quality": "Javob sifat tekshiruvidan o'tmadi."}
# lowest plan rank that unlocks each feature, matching NEEDS in bot/plans.py
FEATURES = (("Tayyor javoblar", 1), ("Ish vaqti va javob uslubi", 1), ("Kunlik hisobot", 1),
            ("Profil: ism, bio, rasm", 2), ("Guruhlar va moderatsiya", 3))


class AccountApi:
    def __init__(self, assistant, invoice: Callable[[int, str, str, int], Awaitable[str]],
                 run: Callable[[Awaitable], object]):
        self.assistant = assistant
        self._invoice = invoice  # invoice(telegram_id, lang, plan, stars) -> Telegram invoice link
        self._run = run

    def handle(self, method: str, path: str, body: dict, uid: int) -> tuple[int, dict]:
        return self._run(self.dispatch(method, path, body, uid))

    async def dispatch(self, method: str, path: str, body: dict, uid: int) -> tuple[int, dict]:
        user = await self.assistant.services.users.get_by_telegram_id(uid)
        if user is None:
            return 409, {"error": "Avval botda /start bosing"}
        if user.is_banned:
            return 403, {"error": "Hisobingiz bloklangan"}
        route = {("GET", "/api/account"): self._status, ("POST", "/api/account/buy"): self._buy,
                 ("POST", "/api/account/trial"): self._trial, ("POST", "/api/account/promo"): self._promo,
                 ("POST", "/api/account/try"): self._try}.get((method, path))
        if route is None:
            return 404, {"error": "Topilmadi"}
        return await route(user, body)

    async def _status(self, user, body: dict) -> tuple[int, dict]:
        bot, usage = self.assistant, self.assistant.services.usage
        snap = await usage.snapshot(user.id)
        plan = snap["plan"]
        sub = await usage.subscription(user.id)
        expires = sub.expires_at if plan != "free" and sub else None
        level = RANK.get(plan, 0)
        plans = [{"id": pid, "name": NAMES[pid], "price": bot.price(pid),
                  "replies": DEFAULT_LIMITS[pid]["reply"].value, "chats": DEFAULT_LIMITS[pid]["chat"].value,
                  "commands": DEFAULT_LIMITS[pid]["agent"].value, "info": INFO_LIMITS[pid],
                  "features": [{"name": name, "on": RANK[pid] >= need} for name, need in FEATURES],
                  "available": RANK[pid] >= level, "current": pid == plan}
                 for pid in SOLD]
        return 200, {
            "plan": plan, "name": NAMES[plan], "days": PREMIUM_DAYS, "trial_days": TRIAL_DAYS,
            "expires": expires.timestamp() if expires else None,
            "days_left": max(0, -int((datetime.now(timezone.utc) - expires).total_seconds() // 86400))
            if expires else None,
            "trial": level == 0 and user.telegram_id not in bot.store.growth.get("trials", []),
            "usage": {name: {"used": row["used"], "limit": row["limit"]} for name, row in snap["features"].items()},
            "plans": plans,
        }

    async def _buy(self, user, body: dict) -> tuple[int, dict]:
        plan = body.get("plan")
        if plan not in SOLD:
            return 400, {"error": "Bunday tarif yo'q"}
        if not await self.assistant.can_take(user, plan):
            return 409, {"error": "Sizda bundan yuqori tarif faol"}
        try:
            link = await self._invoice(user.telegram_id, user.language_code, plan, self.assistant.price(plan))
        except Exception:
            log.exception("invoice link failed user=%s", user.telegram_id)
            return 502, {"error": "To'lov oynasi ochilmadi. Botdagi Tariflar tugmasidan urinib ko'ring."}
        return 200, {"link": link}

    async def _trial(self, user, body: dict) -> tuple[int, dict]:
        before = await self.assistant.level(user)
        await self.assistant.start_trial(user)
        if before or not await self.assistant.level(user):
            return 409, {"error": "Sinov muddati allaqachon ishlatilgan"}
        return 200, {"ok": True}

    async def _promo(self, user, body: dict) -> tuple[int, dict]:
        code = body.get("code")
        if not isinstance(code, str) or not 0 < len(code.strip()) <= 32:
            return 400, {"error": "Promokodni kiriting"}
        outs = await self.assistant.redeem(user, code)
        lang = user.language_code
        for key in ("promo_bad", "higher_active"):
            if outs[0].text == t(lang, key):
                return 409, {"error": outs[0].text}
        self.assistant.flush()
        return 200, {"message": outs[0].text}

    async def _try(self, user, body: dict) -> tuple[int, dict]:
        """What would the bot answer to this customer message? Nothing is sent or stored."""
        question = body.get("text")
        if not isinstance(question, str) or not question.strip() or len(question) > QUESTION_MAX:
            return 400, {"error": f"Savolni yozing ({QUESTION_MAX} belgigacha)"}
        result = await self.assistant.preview_reply(user, question.strip())
        error = result.get("error")
        if error:
            status, message = ERRORS[error]
            return status, {"error": message}
        return 200, {**result, "why": WHY.get(result["why"], "")}
