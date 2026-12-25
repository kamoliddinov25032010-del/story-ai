"""Reasons to come back: a weekly digest with time saved, repeated questions the knowledge base
does not answer, customers waiting on a price, ready-made knowledge templates, inline quick
replies, and a group FAQ command.

Everything here reads data the bot already keeps. Nothing is sent to a customer by this module:
follow-ups are only suggested to the owner, who copies or edits them.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from app.bot.store import Owner

MINUTES_PER_ANSWER = 2  # rough time an owner saves for each reply the bot sent
DIGEST_HOUR = 9  # local time, on Mondays
GAP_THRESHOLD = 3  # the same unanswered question this many times
GAP_MAX = 200  # kept per owner; the least asked are dropped first
LEAD_HOURS = 48  # a price question with no answer for this long
PRICE_WORDS = re.compile(r"narx|qancha|necha|so.?m|price|cost|цена|стоим|сколько|сум", re.IGNORECASE)

TEMPLATES = {
    "1": ("Kurs", "Ingliz tili kursi. Narx: 400 000 so'm/oy. Manzil: [manzilni yozing]. "
                  "Dars jadvali: [kun va vaqt]. Birinchi sinov darsi bepul. Ro'yxatdan o'tish uchun ism va telefon raqam yuboring."),
    "2": ("Go'zallik salon", "Sartaroshxona va go'zallik salon. Xizmatlar va narxlar: [ro'yxat]. "
                             "Ish vaqti: [vaqt]. Yozilish uchun kerakli xizmat va qulay vaqtni yozing."),
    "3": ("Do'kon", "Do'konimiz mahsulotlari: [kategoriyalar]. Yetkazib berish: [shart va narx]. "
                    "To'lov usullari: naqd va karta. Buyurtma uchun mahsulot nomi va manzilni yozing."),
    "4": ("Klinika", "Klinikamiz xizmatlari: [ro'yxat]. Qabul vaqti: [vaqt]. Shifokor qabuliga yozilish uchun "
                     "ism, telefon va kerakli mutaxassisni yozing. Shoshilinch holatda 103 ga qo'ng'iroq qiling."),
}

STRINGS = {
    "uz": {
        "digest": "📅 Haftalik xulosa\n\nJavoblar: {answered}\nJavobsiz savollar: {missed}\nJavob ulushi: {rate}\n"
                  "Tejalgan vaqt: taxminan {hours} soat\n\nKo'p so'ralgan savollar:\n{top}",
        "gap": "💡 Mijozlar «{q}» deb {n} marta so'radi, lekin bilim bazasida javob yo'q. /info orqali javobni qo'shing.",
        "lead": "⏳ {who} narx so'radi va 48 soatdan beri javob kutmoqda: «{text}»\n\n"
                "Tavsiya: «Assalomu alaykum, {who}! Savolingizga qaytdim. Hali qiziqyapsizmi?»",
        "tpl_list": "📚 Tayyor shablonlar:\n1 — Kurs\n2 — Go'zallik salon\n3 — Do'kon\n4 — Klinika\n\n"
                    "Qo'llash: /shablon 1 (bilim bazangiz bo'sh bo'lsa)",
        "tpl_done": "✅ «{title}» shabloni bilim bazasiga qo'shildi. Uni /info orqali to'ldiring.",
        "tpl_busy": "Bilim bazangiz allaqachon bor, shablon uni almashtirmaydi. Kerak bo'lsa avval /info orqali tozalang.",
        "tpl_bad": "Bunday shablon yo'q. /shablon deb yozing, ro'yxat chiqadi.",
        "faq": "❓ Tez-tez so'raladigan savollar:\n{items}",
        "faq_none": "Hozircha tayyor javoblar yo'q.",
        "none": "—",
    },
    "ru": {
        "digest": "📅 Недельный итог\n\nОтветов: {answered}\nБез ответа: {missed}\nДоля ответов: {rate}\n"
                  "Сэкономлено времени: около {hours} ч\n\nЧасто спрашивают:\n{top}",
        "gap": "💡 Клиенты спросили «{q}» {n} раз, а в базе знаний ответа нет. Добавьте его через /info.",
        "lead": "⏳ {who} спросил о цене и ждёт ответа уже 48 часов: «{text}»\n\n"
                "Совет: «Здравствуйте, {who}! Возвращаюсь к вашему вопросу. Вам ещё интересно?»",
        "tpl_list": "📚 Готовые шаблоны:\n1 — Курсы\n2 — Салон красоты\n3 — Магазин\n4 — Клиника\n\n"
                    "Применить: /shablon 1 (если база знаний пустая)",
        "tpl_done": "✅ Шаблон «{title}» добавлен в базу знаний. Дополните его через /info.",
        "tpl_busy": "База знаний уже есть, шаблон её не заменит. Если нужно, сначала очистите её через /info.",
        "tpl_bad": "Такого шаблона нет. Напишите /shablon, появится список.",
        "faq": "❓ Частые вопросы:\n{items}",
        "faq_none": "Готовых ответов пока нет.",
        "none": "—",
    },
    "en": {
        "digest": "📅 Weekly summary\n\nReplies: {answered}\nUnanswered: {missed}\nReply rate: {rate}\n"
                  "Time saved: about {hours} h\n\nMost asked:\n{top}",
        "gap": "💡 Customers asked «{q}» {n} times and the knowledge base has no answer. Add it with /info.",
        "lead": "⏳ {who} asked about the price and has waited 48 hours: «{text}»\n\n"
                "Suggestion: «Hi {who}! Coming back to your question. Are you still interested?»",
        "tpl_list": "📚 Ready-made templates:\n1 — Course\n2 — Beauty salon\n3 — Shop\n4 — Clinic\n\n"
                    "Use: /shablon 1 (when the knowledge base is empty)",
        "tpl_done": "✅ Template «{title}» added to the knowledge base. Complete it with /info.",
        "tpl_busy": "The knowledge base already has content, a template will not replace it. Clear it with /info first if needed.",
        "tpl_bad": "No such template. Type /shablon to see the list.",
        "faq": "❓ Frequently asked:\n{items}",
        "faq_none": "No ready-made answers yet.",
        "none": "—",
    },
}


def _s(lang: str) -> dict[str, str]:
    return STRINGS.get(lang) or STRINGS["uz"]


def gap_key(text: str) -> str:
    """Normalised question text, so small differences in wording count as the same question."""
    if text.startswith("["):  # media placeholders such as [voice]
        return ""
    key = re.sub(r"[^\w\s]", "", text.lower()).strip()[:60]
    return key if len(key) >= 4 else ""


class EngagementFeatures:
    def note_customer_chat(self, owner: Owner, chat_id: int, who: str, text: str) -> None:
        """Remember the last customer message of a chat, until the owner answers it."""
        owner.open_chats[str(chat_id)] = {"at": datetime.now(timezone.utc).isoformat(),
                                          "who": who[:40], "text": text[:120]}

    def note_owner_reply(self, owner: Owner, chat_id: int) -> None:
        owner.open_chats.pop(str(chat_id), None)
        owner.lead_alerted.pop(str(chat_id), None)

    def note_gap(self, owner: Owner, text: str) -> None:
        key = gap_key(text)
        if not key:
            return
        owner.gap_counts[key] = owner.gap_counts.get(key, 0) + 1
        if len(owner.gap_counts) > GAP_MAX:
            del owner.gap_counts[min(owner.gap_counts, key=owner.gap_counts.get)]

    def digest_text(self, owner: Owner, lang: str, now: datetime) -> str:
        s = _s(lang)
        since = (now - timedelta(days=7)).strftime("%Y-%m-%d")
        answered = sum(count for day, count in owner.days.items() if day >= since)
        missed = sum(count for day, count in owner.unanswered_days.items() if day >= since)
        handled = answered + missed
        rate = f"{round(100 * answered / handled)}%" if handled else s["none"]
        top = sorted(owner.gap_counts.items(), key=lambda kv: -kv[1])[:3]
        top_text = "\n".join(f"• {q} ({n})" for q, n in top) or s["none"]
        return s["digest"].format(answered=answered, missed=missed, rate=rate,
                                  hours=round(answered * MINUTES_PER_ANSWER / 60, 1), top=top_text)

    def engagement_tick(self, owner: Owner, lang: str, now: datetime) -> list:
        """Called about once a minute from the scheduler. Each alert is sent once."""
        from app.bot.assistant import Out

        s, outs = _s(lang), []
        week = now.strftime("%G-W%V")
        if (now.weekday() == 0 and now.hour >= DIGEST_HOUR and owner.digest_week != week
                and (owner.answered or owner.unanswered_days)):
            owner.digest_week = week
            outs.append(Out(owner.telegram_id, self.digest_text(owner, lang, now)))
        if now.hour >= DIGEST_HOUR:
            for question, count in list(owner.gap_counts.items()):
                if count >= GAP_THRESHOLD and owner.gap_alerted.get(question) != week:
                    owner.gap_alerted[question] = week
                    outs.append(Out(owner.telegram_id, s["gap"].format(q=question, n=count)))
        cutoff = datetime.now(timezone.utc) - timedelta(hours=LEAD_HOURS)
        for chat, info in list(owner.open_chats.items()):
            if chat in owner.lead_alerted or not PRICE_WORDS.search(info["text"]):
                continue
            if datetime.fromisoformat(info["at"]) < cutoff:
                owner.lead_alerted[chat] = week
                outs.append(Out(owner.telegram_id, s["lead"].format(who=info["who"], text=info["text"])))
        return outs

    def template_reply(self, tg: int, lang: str, arg: str) -> str:
        s = _s(lang)
        owner = self.store.owner(tg)
        if not arg:
            return s["tpl_list"]
        if arg not in TEMPLATES:
            return s["tpl_bad"]
        if owner.info:
            return s["tpl_busy"]
        title, info = TEMPLATES[arg]
        owner.info = info
        return s["tpl_done"].format(title=title)

    def inline_results(self, tg: int, query: str) -> list[tuple[str, str]]:
        """The owner's ready-made answers that match what they typed after the bot's name."""
        owner = self.store.owners.get(tg)
        if owner is None:
            return []
        q = (query or "").strip().lower()
        return [(keyword, answer) for keyword, answer in owner.quick.items()
                if not q or q in keyword.lower()][:20]

    def group_faq_text(self, owner: Owner, lang: str) -> str:
        s = _s(lang)
        if not owner.quick:
            return s["faq_none"]
        return s["faq"].format(items="\n".join(f"• {keyword}" for keyword in list(owner.quick)[:10]))
