"""Reasons to come back: a weekly digest with time saved, repeated questions the knowledge base
does not answer, customers waiting on a price, ready-made knowledge templates, inline quick
replies, and a group FAQ command.

Everything here reads data the bot already keeps. Nothing is sent to a customer by this module:
follow-ups are only suggested to the owner, who copies or edits them.
"""
from __future__ import annotations

import hashlib
import logging
import re
from datetime import datetime, timedelta, timezone

from app.bot.store import Owner, answers_by_day
from app.errors import QuotaExceeded

log = logging.getLogger("storyai.engagement")

USERS_PAGE = 15  # admin user list page size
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
    "5": ("Restoran va kafe", "Restoran va kafe. Menyu: [taomlar va narxlar]. Ish vaqti: [vaqt]. "
                              "Stol band qilish uchun sana, vaqt va odamlar sonini yozing. Yetkazib berish: [shart va narx]."),
    "6": ("Ustaxona (servis)", "Ustaxonamiz xizmatlari: [ro'yxat va narxlar]. Ish vaqti: [vaqt]. "
                               "Buyurtma uchun mashina yoki texnika turi, muammo va telefon raqamingizni yozing. Ustaxonaga keltirish mumkin: [manzil]."),
}

STRINGS = {
    "uz": {
        "digest": "📅 Haftalik xulosa\n\nJavoblar: {answered}\nJavobsiz savollar: {missed}\nJavob ulushi: {rate}\n"
                  "Tejalgan vaqt: taxminan {hours} soat\n\nKo'p so'ralgan savollar:\n{top}",
        "gap": "💡 Mijozlar «{q}» deb {n} marta so'radi, lekin bilim bazasida javob yo'q. /info orqali javobni qo'shing.",
        "lead": "⏳ {who} narx so'radi va 48 soatdan beri javob kutmoqda: «{text}»\n\n"
                "Tavsiya: «Assalomu alaykum, {who}! Savolingizga qaytdim. Hali qiziqyapsizmi?»",
        "tpl_list": "📚 Tayyor shablonlar:\n1 — Kurs\n2 — Go'zallik salon\n3 — Do'kon\n4 — Klinika\n5 — Restoran va kafe\n6 — Ustaxona (servis)\n\n"
                    "Tugmani bosing. Shablon bilim bazangiz bo'sh bo'lsa qo'llanadi.",
        "tpl_done": "✅ «{title}» shabloni bilim bazasiga qo'shildi. Uni /info orqali to'ldiring.",
        "tpl_busy": "Bilim bazangiz allaqachon bor, shablon uni almashtirmaydi. Kerak bo'lsa avval /info orqali tozalang.",
        "tpl_bad": "Bunday shablon yo'q.",
        "faq": "❓ Tez-tez so'raladigan savollar:\n{items}",
        "faq_none": "Hozircha tayyor javoblar yo'q.",
        "none": "—",
        "btn_templates": "📚 Tayyor shablonlar",
        "tpl_menu": "Qaysi soha uchun shablon kerak? Tanlang. Shablon faqat bilim bazangiz bo'sh bo'lganda qo'llanadi.",
        "btn_digest": "📅 Haftalik xulosa", "faq_posted": "✅ Savollar ro'yxati guruhga joylandi.",
        "btn_faqpost": "📋 Savollar ro'yxatini guruhga joylash",
        "btn_gap_ai": "🤖 AI javob taslagi",
        "btn_gap_ok": "✅ Bilim bazasiga qo'shish",
        "btn_gap_no": "❌ Rad etish",
        "milestone": '🎉 {n} ta javob berildi! Bu taxminan {hours} soat vaqtingizni tejadi. Davom eting!',
        "gap_ai_none": "🤖 AI bu savolga bilim bazasidan javob topa olmadi. Javobni o'zingiz yozib /info orqali qo'shing.",
        "gap_ai_draft": "🤖 AI taslagi:\n\nSavol: {q}\nJavob: {a}\n\nBilim bazasiga qo'shilsinmi? Mijozlarga hech narsa yuborilmaydi.",
        "gap_ai_expired": "Bu taklif eskirgan. Savol yana takrorlansa, qayta urinib ko'ring.",
        "gap_ai_done": "✅ Javob bilim bazasiga qo'shildi.",
        "gap_ai_rejected": "Taklif rad etildi.",
        "gap_ai_full": "Bilim bazasi to'lib qoldi. Avval /info orqali matnni qisqartiring.",
        "btn_active": "🟢 Faol foydalanuvchilar", "btn_next": "Keyingi ➡️", "btn_prev": "⬅️ Oldingi",
        "active_title": "🟢 So'nggi 7 kunda faol: {count}", "users_title": "👥 Foydalanuvchilar: {count} (sahifa {page})",
        "last_seen": "Oxirgi faollik", "active_7d": "Faol (7 kun)", "never": "yo'q",
    },
    "ru": {
        "digest": "📅 Недельный итог\n\nОтветов: {answered}\nБез ответа: {missed}\nДоля ответов: {rate}\n"
                  "Сэкономлено времени: около {hours} ч\n\nЧасто спрашивают:\n{top}",
        "gap": "💡 Клиенты спросили «{q}» {n} раз, а в базе знаний ответа нет. Добавьте его через /info.",
        "lead": "⏳ {who} спросил о цене и ждёт ответа уже 48 часов: «{text}»\n\n"
                "Совет: «Здравствуйте, {who}! Возвращаюсь к вашему вопросу. Вам ещё интересно?»",
        "tpl_list": "📚 Готовые шаблоны:\n1 — Курсы\n2 — Салон красоты\n3 — Магазин\n4 — Клиника\n5 — Ресторан и кафе\n6 — Автосервис\n\n"
                    "Выберите кнопкой. Шаблон применяется, если база знаний пуста.",
        "tpl_done": "✅ Шаблон «{title}» добавлен в базу знаний. Дополните его через /info.",
        "tpl_busy": "База знаний уже есть, шаблон её не заменит. Если нужно, сначала очистите её через /info.",
        "tpl_bad": "Такого шаблона нет.",
        "faq": "❓ Частые вопросы:\n{items}",
        "faq_none": "Готовых ответов пока нет.",
        "none": "—",
        "btn_templates": "📚 Готовые шаблоны",
        "tpl_menu": "Для какой сферы нужен шаблон? Шаблон применяется, только если база знаний пуста.",
        "btn_digest": "📅 Недельный итог", "faq_posted": "✅ Список вопросов опубликован в группе.",
        "btn_faqpost": "📋 Опубликовать вопросы в группе",
        "btn_gap_ai": "🤖 Черновик ответа от ИИ",
        "btn_gap_ok": "✅ Добавить в базу знаний",
        "btn_gap_no": "❌ Отклонить",
        "milestone": '🎉 Бот ответил на {n} сообщений! Это примерно {hours} ч вашего времени. Так держать!',
        "gap_ai_none": "🤖 ИИ не нашёл ответа в базе знаний. Напишите ответ сами и добавьте через /info.",
        "gap_ai_draft": "🤖 Черновик ИИ:\n\nВопрос: {q}\nОтвет: {a}\n\nДобавить в базу знаний? Клиентам ничего не отправляется.",
        "gap_ai_expired": "Это предложение устарело. Попробуйте снова, когда вопрос повторится.",
        "gap_ai_done": "✅ Ответ добавлен в базу знаний.",
        "gap_ai_rejected": "Предложение отклонено.",
        "gap_ai_full": "База знаний заполнена. Сначала сократите текст через /info.",
        "btn_active": "🟢 Активные пользователи", "btn_next": "Далее ➡️", "btn_prev": "⬅️ Назад",
        "active_title": "🟢 Активны за 7 дней: {count}", "users_title": "👥 Пользователи: {count} (стр. {page})",
        "last_seen": "Последняя активность", "active_7d": "Активны (7 дней)", "never": "нет",
    },
    "en": {
        "digest": "📅 Weekly summary\n\nReplies: {answered}\nUnanswered: {missed}\nReply rate: {rate}\n"
                  "Time saved: about {hours} h\n\nMost asked:\n{top}",
        "gap": "💡 Customers asked «{q}» {n} times and the knowledge base has no answer. Add it with /info.",
        "lead": "⏳ {who} asked about the price and has waited 48 hours: «{text}»\n\n"
                "Suggestion: «Hi {who}! Coming back to your question. Are you still interested?»",
        "tpl_list": "📚 Ready-made templates:\n1 — Course\n2 — Beauty salon\n3 — Shop\n4 — Clinic\n5 — Restaurant and cafe\n6 — Repair shop\n\n"
                    "Pick one with a button. It is applied when the knowledge base is empty.",
        "tpl_done": "✅ Template «{title}» added to the knowledge base. Complete it with /info.",
        "tpl_busy": "The knowledge base already has content, a template will not replace it. Clear it with /info first if needed.",
        "tpl_bad": "No such template.",
        "faq": "❓ Frequently asked:\n{items}",
        "faq_none": "No ready-made answers yet.",
        "none": "—",
        "btn_templates": "📚 Ready-made templates",
        "tpl_menu": "Which field needs a template? A template is applied only when the knowledge base is empty.",
        "btn_digest": "📅 Weekly summary", "faq_posted": "✅ The question list was posted to the group.",
        "btn_faqpost": "📋 Post questions to the group",
        "btn_gap_ai": "🤖 AI draft answer",
        "btn_gap_ok": "✅ Add to knowledge base",
        "btn_gap_no": "❌ Reject",
        "milestone": '🎉 {n} replies sent! That is about {hours} hours of your time saved. Keep going!',
        "gap_ai_none": "🤖 The AI found no answer in your knowledge base. Write one yourself and add it with /info.",
        "gap_ai_draft": "🤖 AI draft:\n\nQuestion: {q}\nAnswer: {a}\n\nAdd it to the knowledge base? Nothing is sent to customers.",
        "gap_ai_expired": "This suggestion has expired. Try again when the question comes back.",
        "gap_ai_done": "✅ The answer was added to the knowledge base.",
        "gap_ai_rejected": "Suggestion rejected.",
        "gap_ai_full": "The knowledge base is full. Shorten it with /info first.",
        "btn_active": "🟢 Active users", "btn_next": "Next ➡️", "btn_prev": "⬅️ Back",
        "active_title": "🟢 Active in the last 7 days: {count}", "users_title": "👥 Users: {count} (page {page})",
        "last_seen": "Last activity", "active_7d": "Active (7 days)", "never": "none",
    },
}


def _s(lang: str) -> dict[str, str]:
    return STRINGS.get(lang) or STRINGS["uz"]


def gap_hash(question: str) -> str:
    """Short id that fits in a button callback (the question itself is too long for one)."""
    return hashlib.sha1(question.encode()).hexdigest()[:10]


def gap_key(text: str) -> str:
    """Normalised question text, so small differences in wording count as the same question."""
    if text.startswith("["):  # media placeholders such as [voice]
        return ""
    key = re.sub(r"[^\w\s]", "", text.lower()).strip()[:60]
    return key if len(key) >= 4 else ""


def digest_numbers(owner: Owner, now: datetime) -> dict:
    """Last seven days in plain numbers; shared by the bot's digest and the Mini App."""
    since = (now - timedelta(days=6)).strftime("%Y-%m-%d")  # today and the six days before it
    answered = sum(count for day, count in answers_by_day(owner).items() if day >= since)
    missed = sum(count for day, count in owner.unanswered_days.items() if day >= since)
    handled = answered + missed
    top = sorted(owner.gap_counts.items(), key=lambda kv: -kv[1])[:3]
    return {
        "answered": answered,
        "missed": missed,
        "rate": round(100 * answered / handled) if handled else None,
        "hours": round(answered * MINUTES_PER_ANSWER / 60, 1),
        "top": [{"question": q, "count": n} for q, n in top],
    }


def repeated_questions(owner: Owner, limit: int = 10) -> list[dict]:
    """Questions the bot could not answer, most asked first."""
    top = sorted(owner.gap_counts.items(), key=lambda kv: -kv[1])[:limit]
    return [{"question": q, "count": n} for q, n in top if n >= 2]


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
        figures = digest_numbers(owner, now)
        rate = f"{figures['rate']}%" if figures["rate"] is not None else s["none"]
        top_text = "\n".join(f"• {row['question']} ({row['count']})" for row in figures["top"]) or s["none"]
        return s["digest"].format(answered=figures["answered"], missed=figures["missed"], rate=rate,
                                  hours=figures["hours"], top=top_text)

    def engagement_tick(self, owner: Owner, lang: str, now: datetime) -> list:
        """Called about once a minute from the scheduler. Each alert is sent once."""
        from app.bot.assistant import Out

        s, outs = _s(lang), []
        week = now.strftime("%G-W%V")
        if (now.weekday() == 0 and now.hour >= DIGEST_HOUR and owner.digest_week != week
                and (owner.answered or owner.unanswered_days)):
            owner.digest_week = week
            outs.append(Out(owner.telegram_id, self.digest_text(owner, lang, now)))
        while owner.milestones_due:
            count = owner.milestones_due.pop(0)
            outs.append(Out(owner.telegram_id, s["milestone"].format(n=count, hours=round(count * MINUTES_PER_ANSWER / 60, 1))))
        if now.hour >= DIGEST_HOUR:
            for question, count in list(owner.gap_counts.items()):
                if count >= GAP_THRESHOLD and owner.gap_alerted.get(question) != week:
                    owner.gap_alerted[question] = week
                    outs.append(Out(owner.telegram_id, s["gap"].format(q=question, n=count),
                                    buttons=[[(s["btn_gap_ai"], f"aiq:{gap_hash(question)}")]]))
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

    async def users_page(self, tg: int, lang: str, page: int) -> list:
        from app.bot.assistant import Out
        from app.bot.texts import t

        s = _s(lang)
        owners = sorted(self.store.owners.values(), key=self.last_day, reverse=True)
        pages = max(1, -(-len(owners) // USERS_PAGE))
        page = min(max(page, 0), pages - 1)
        rows = []
        for owner in owners[page * USERS_PAGE:(page + 1) * USERS_PAGE]:
            record = await self.services.users.get_by_telegram_id(owner.telegram_id)
            name = (record.first_name if record else None) or "?"
            rows.append([(f"{name} · {owner.telegram_id} · {self.last_day(owner) or '—'}"[:50], f"a:u:{owner.telegram_id}")])
        nav = []
        if page > 0:
            nav.append((s["btn_prev"], f"a:users:{page - 1}"))
        if page < pages - 1:
            nav.append((s["btn_next"], f"a:users:{page + 1}"))
        if nav:
            rows.append(nav)
        rows.append([(t(lang, "b_back"), "a:panel")])
        return [Out(tg, s["users_title"].format(count=len(owners), page=page + 1), buttons=rows)]

    async def active_page(self, tg: int, lang: str) -> list:
        from app.bot.assistant import Out
        from app.bot.texts import t

        s = _s(lang)
        active = self.active_owners(f"{self.local_now():%Y-%m-%d}")
        rows = []
        for owner in active[:30]:
            record = await self.services.users.get_by_telegram_id(owner.telegram_id)
            name = (record.first_name if record else None) or "?"
            rows.append([(f"{name} · {owner.telegram_id} · {self.last_day(owner)}"[:50], f"a:u:{owner.telegram_id}")])
        rows.append([(t(lang, "b_back"), "a:panel")])
        return [Out(tg, s["active_title"].format(count=len(active)), buttons=rows)]

    def template_menu(self, tg: int, lang: str) -> list:
        from app.bot.assistant import Out

        s = _s(lang)
        rows = [[(f"{title}", f"tpl:{key}")] for key, (title, _) in TEMPLATES.items()]
        return [Out(tg, s["tpl_menu"], buttons=rows)]

    def template_callback(self, tg: int, lang: str, key: str) -> list:
        from app.bot.assistant import Out

        return [Out(tg, self.template_reply(tg, lang, key))]

    async def gap_ai_draft(self, tg: int, lang: str, digest: str) -> list:
        """The AI drafts an answer from the knowledge base. It is only a suggestion: the owner approves it."""
        from app.bot.assistant import Out
        from app.bot.texts import t

        s, owner = _s(lang), self.store.owner(tg)
        question = next((q for q in owner.gap_counts if gap_hash(q) == digest), None)
        if question is None:
            return [Out(tg, s["gap_ai_expired"])]
        if not owner.info.strip():
            return [Out(tg, s["gap_ai_none"])]
        from app.bot import profiles

        user = await self.services.users.get_by_telegram_id(tg)
        if user is None:
            return [Out(tg, s["gap_ai_expired"])]
        try:
            await self.services.usage.consume(user.id, "reply")  # an AI call like any other
        except QuotaExceeded:
            return [Out(tg, t(lang, "quota"))]
        try:
            result = (await self.services.ai.generate_reply(owner.info, [], question, "normal",
                                                            kind=profiles.kind_of(owner))).data
        except Exception:
            await self.services.usage.refund(user.id, "reply")
            log.exception("gap draft failed owner=%s", tg)
            return [Out(tg, s["gap_ai_none"])]
        if not result.can_answer or not result.reply.strip():
            return [Out(tg, s["gap_ai_none"])]
        owner.gap_suggestions[digest] = result.reply.strip()[:1000]
        self.save()
        return [Out(tg, s["gap_ai_draft"].format(q=question, a=owner.gap_suggestions[digest]),
                    buttons=[[(s["btn_gap_ok"], f"aiok:{digest}")], [(s["btn_gap_no"], f"aino:{digest}")]])]

    def gap_ai_accept(self, tg: int, lang: str, digest: str, limit: int = 8000) -> list:
        from app.bot.assistant import Out

        s, owner = _s(lang), self.store.owner(tg)
        answer = owner.gap_suggestions.pop(digest, None)
        question = next((q for q in owner.gap_counts if gap_hash(q) == digest), None)
        if answer is None or question is None:
            return [Out(tg, s["gap_ai_expired"])]
        entry = f"Savol: {question}\nJavob: {answer}"
        if len(owner.info) + len(entry) + 2 > limit:
            owner.gap_suggestions[digest] = answer  # keep it so the owner can shorten the knowledge base first
            return [Out(tg, s["gap_ai_full"])]
        owner.info = f"{owner.info.rstrip()}\n\n{entry}" if owner.info else entry
        owner.gap_counts.pop(question, None)
        self.save()
        return [Out(tg, s["gap_ai_done"])]

    def gap_ai_reject(self, tg: int, lang: str, digest: str) -> list:
        from app.bot.assistant import Out

        self.store.owner(tg).gap_suggestions.pop(digest, None)
        self.save()
        return [Out(tg, _s(lang)["gap_ai_rejected"])]

    @staticmethod
    def last_day(owner: Owner) -> str:
        counts = [*answers_by_day(owner).items(), *owner.unanswered_days.items()]
        days = [day for day, count in counts if count]  # a day with nothing in it is not activity
        return max(days) if days else ""

    def active_owners(self, today: str) -> list[Owner]:
        """Owners with any reply or missed question in the last 7 days, most recent first."""
        since = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=6)).strftime("%Y-%m-%d")
        rows = [o for o in self.store.owners.values() if self.last_day(o) >= since]
        return sorted(rows, key=self.last_day, reverse=True)

    def last_seen_text(self, owner: Owner | None, lang: str) -> str:
        s = _s(lang)
        return f"{s['last_seen']}: {self.last_day(owner) or s['never']}" if owner else f"{s['last_seen']}: {s['never']}"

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
