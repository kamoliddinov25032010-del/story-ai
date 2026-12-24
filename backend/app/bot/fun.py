"""Free extras that bring people back: AI chat (/chat), a daily quiz (/quiz, /score) and central bank rates (/kurs).

Texts live here and are merged into `texts.TEXTS`, so every language table keeps the same keys.
The quiz bank is Uzbek only for now. Rates come from the Central Bank of Uzbekistan's public JSON feed.
"""
from __future__ import annotations

import logging
from collections import deque
from datetime import timedelta
from typing import Awaitable, Callable

from app.bot.fun_texts import FUN_TEXTS
from app.bot.texts import t
from app.errors import QuotaExceeded

log = logging.getLogger("storyai.fun")

CHAT_TURNS = 10  # exchanges remembered per person (a user line and a bot line each)
CHAT_TTL_SECONDS = 24 * 3600  # the history is forgotten after a day of silence
CHAT_INPUT_MAX = 1000
RATES_URL = "https://cbu.uz/ru/arkhiv-kursov-valyut/json/"
RATES_TTL_SECONDS = 3600
RATE_CODES = ("USD", "EUR", "RUB")

# (question, options, index of the right option). One question per day, the same for everyone.
QUIZ: tuple[tuple[str, tuple[str, ...], int], ...] = (
    ("O'zbekistonning poytaxti qaysi shahar?", ("Samarqand", "Toshkent", "Buxoro", "Xiva"), 1),
    ("Suvning kimyoviy formulasi qaysi?", ("CO2", "H2O", "O2", "NaCl"), 1),
    ("Bir yilda taxminan necha hafta bor?", ("40", "52", "60", "30"), 1),
    ("Eng katta okean qaysi?", ("Atlantika", "Hind", "Tinch", "Shimoliy Muz"), 2),
    ("Yerning yagona tabiiy yo'ldoshi qaysi?", ("Mars", "Oy", "Venera", "Yupiter"), 1),
    ("2 + 2 * 2 nechaga teng?", ("6", "8", "4", "10"), 0),
    ("Bir kilometrda necha metr bor?", ("100", "10", "1000", "10000"), 2),
    ("Quyosh tizimidagi eng katta sayyora qaysi?", ("Mars", "Yer", "Saturn", "Yupiter"), 3),
    ("Odam skeletida taxminan necha suyak bor?", ("106", "206", "306", "156"), 1),
    ("Amir Temur poytaxt qilib qaysi shaharni tanlagan?", ("Samarqand", "Buxoro", "Xiva", "Toshkent"), 0),
    ('Fransiya poytaxti qaysi?', ('Lion', 'Parij', 'Marsel', 'Nitssa'), 1),
    ('Bir sutkada necha daqiqa bor?', ('1440', '1200', '3600', '960'), 0),
    ('Eng tez yuguradigan quruqlik hayvoni qaysi?', ('Sher', 'Ot', 'Gepard', "Bo'ri"), 2),
    ('Alisher Navoiyning besh dostoni qanday ataladi?', ('Devon', 'Xamsa', "Qutadg'u bilig", 'Boburnoma'), 1),
    ('Kompyuterning "miyasi" nima?', ('Monitor', 'Protsessor', 'Klaviatura', 'Printer'), 1),
    ('Oltinning kimyoviy belgisi qaysi?', ('Ag', 'Fe', 'Au', 'Cu'), 2),
    ("Uchburchak ichki burchaklari yig'indisi necha gradus?", ('90', '180', '270', '360'), 1),
    ('Yaponiya pul birligi qaysi?', ('Yuan', 'Von', 'Iyena', 'Rupiya'), 2),
    ("Eng baland tog' cho'qqisi qaysi?", ('Everest', 'Elbrus', 'Kilimanjaro', 'Monblan'), 0),
    ('Al-Xorazmiy qaysi fan asoschilaridan?', ('Algebra', 'Botanika', 'Geologiya', 'Tilshunoslik'), 0),
    ('Kamalakda nechta rang bor?', ('5', '6', '7', '8'), 2),
    ('1 bayt necha bit?', ('4', '8', '16', '32'), 1),
    ('Qaysi sayyora "qizil sayyora" deyiladi?', ('Venera', 'Mars', 'Merkuriy', 'Neptun'), 1),
    ('Orol dengizi qaysi ikki daryodan suv oladi?', ('Amudaryo va Sirdaryo', 'Zarafshon va Chirchiq', 'Volga va Ural', 'Nil va Kongo'), 0),
)




async def fetch_cbu_rates() -> list[dict]:
    import httpx  # imported here: only the rates feature needs it

    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(RATES_URL)
        response.raise_for_status()
        rows = response.json()
    if not isinstance(rows, list):
        raise ValueError("unexpected rates payload")
    return rows


class FunFeatures:
    """Mixed into `Assistant`. Needs services, store, settings, now, local_now, plan_buttons and the chat state set up in __init__."""

    def init_fun(self, fetch: Callable[[], Awaitable[list[dict]]] = fetch_cbu_rates) -> None:
        self._chatting: set[int] = set()
        self._chat: dict[int, deque] = {}
        self._chat_seen: dict[int, float] = {}
        self._rates: tuple[float, list[dict]] | None = None
        self.rates_fetch = fetch

    # ---------------------------------------------------------------- AI chat
    def chat_start(self, tg: int, lang: str) -> list:
        from app.bot.assistant import Out

        self._chatting.add(tg)
        return [Out(tg, t(lang, "chat_on"), menu=lang)]

    def chat_reset(self, tg: int, lang: str) -> list:
        from app.bot.assistant import Out

        self._chat.pop(tg, None)
        self._chat_seen.pop(tg, None)
        return [Out(tg, t(lang, "chat_reset"), menu=lang)]

    def _chat_history(self, tg: int) -> deque:
        now = self.now().timestamp()
        if now - self._chat_seen.get(tg, now) > CHAT_TTL_SECONDS:
            self._chat.pop(tg, None)  # quiet for a day: start fresh
        self._chat_seen[tg] = now
        return self._chat.setdefault(tg, deque(maxlen=CHAT_TURNS * 2))

    async def chat_message(self, user, text: str) -> list:
        from app.bot.assistant import Out

        lang, tg = user.language_code, user.telegram_id
        if len(text) > CHAT_INPUT_MAX:
            return [Out(tg, t(lang, "chat_too_long", limit=CHAT_INPUT_MAX), menu=lang)]
        try:
            await self.services.usage.consume(user.id, "chat")
        except QuotaExceeded:
            return [Out(tg, t(lang, "chat_limit"), buttons=self.plan_buttons(lang), menu=lang)]
        history = self._chat_history(tg)
        try:
            reply = await self.services.ai.generate_chat(list(history), text)
        except Exception:  # ServiceUnavailable or a bug: the user is not charged either way
            await self.services.usage.refund(user.id, "chat")
            log.exception("chat failed user=%s", tg)
            return [Out(tg, t(lang, "chat_unavailable"), menu=lang)]
        history.append(("user", text))
        history.append(("bot", reply))
        return [Out(tg, reply, menu=lang)]

    # ---------------------------------------------------------------- daily quiz
    def _quiz_index(self) -> int:
        return self.local_now().date().toordinal() % len(QUIZ)

    def quiz_text(self, tg: int, lang: str) -> list:
        from app.bot.assistant import Out

        owner = self.store.owner(tg)
        index = self._quiz_index()
        question, options, _ = QUIZ[index]
        body = t(lang, "quiz_q", question=question)
        if owner.quiz_day == self.local_now().date().isoformat():
            return [Out(tg, body + "\n\n" + t(lang, "quiz_done", score=owner.quiz_score), menu=lang)]
        buttons = [[(option, f"qz:{index}:{choice}")] for choice, option in enumerate(options)]
        return [Out(tg, body, buttons=buttons)]

    def quiz_answer(self, user, value: str) -> list:
        from app.bot.assistant import Out

        lang, tg = user.language_code, user.telegram_id
        owner = self.store.owner(tg)
        index_text, _, choice_text = value.partition(":")
        if not (index_text.isdigit() and choice_text.isdigit()) or int(index_text) != self._quiz_index():
            return [Out(tg, t(lang, "expired"), menu=lang)]  # a question from an earlier day
        today = self.local_now().date().isoformat()
        if owner.quiz_day == today:
            return [Out(tg, t(lang, "quiz_done", score=owner.quiz_score), menu=lang)]
        question, options, correct = QUIZ[int(index_text)]
        choice = int(choice_text)
        if choice >= len(options):
            return [Out(tg, t(lang, "expired"), menu=lang)]
        owner.quiz_day = today
        if choice == correct:
            owner.quiz_score += 1
            yesterday = (self.local_now().date() - timedelta(days=1)).isoformat()
            owner.quiz_streak = owner.quiz_streak + 1 if owner.quiz_streak_day == yesterday else 1
            owner.quiz_streak_day = today
            text = t(lang, "quiz_right", score=owner.quiz_score) + "\n" + t(lang, "quiz_streak", days=owner.quiz_streak)
            return [Out(tg, text, menu=lang)]
        owner.quiz_streak = 0
        return [Out(tg, t(lang, "quiz_wrong", answer=options[correct], score=owner.quiz_score), menu=lang)]

    def score_text(self, tg: int, lang: str) -> list:
        from app.bot.assistant import Out

        score = self.store.owner(tg).quiz_score
        step = score % 10  # har 10 to'g'ri javob yangi daraja
        bar = "▰" * step + "▱" * (10 - step)
        return [Out(tg, t(lang, "quiz_score", score=score) + f"\n\n🏅 {score // 10 + 1}  {bar}  {step}/10", menu=lang)]

    # ---------------------------------------------------------------- central bank rates
    async def _rates_rows(self) -> list[dict]:
        now = self.now().timestamp()
        if self._rates and now - self._rates[0] < RATES_TTL_SECONDS:
            return self._rates[1]
        rows = await self.rates_fetch()
        self._rates = (now, rows)
        return rows

    async def rates_text(self, tg: int, lang: str) -> list:
        from app.bot.assistant import Out

        try:
            rows = await self._rates_rows()
        except Exception:  # network or format problem: say so, never crash the bot
            log.warning("rates unavailable", exc_info=True)
            return [Out(tg, t(lang, "kurs_fail"), menu=lang)]
        picked = [row for row in rows if row.get("Ccy") in RATE_CODES]
        if not picked:
            return [Out(tg, t(lang, "kurs_fail"), menu=lang)]
        when = str(picked[0].get("Date", ""))
        lines = [t(lang, "kurs_title", date=when)]
        for row in picked:
            line = t(lang, "kurs_line", code=row["Ccy"], nominal=row.get("Nominal", "1"), rate=row.get("Rate", "?"))
            diff = str(row.get("Diff", "")).strip()
            if diff and diff.strip("-0."):  # show the change only when the rate moved
                line += f"  📉 {diff}" if diff.startswith("-") else f"  📈 +{diff.lstrip('+')}"
            lines.append(line)
        return [Out(tg, "\n".join(lines), menu=lang)]
