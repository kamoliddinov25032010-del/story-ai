"""Owner-facing extras: guided setup, ready-made answers (FAQ), guide, feedback and admin commands.

Texts for these features live here and are merged into `texts.TEXTS`, so every
language table keeps the same keys.
"""
from __future__ import annotations

# Guided setup: six questions; the answers become the owner's knowledge base.
SETUP_STEPS = 6

# Ready-made answer topics (Premium). Each topic is saved as quick replies for these customer words.
FAQ_TOPICS: dict[str, tuple[str, ...]] = {
    "price": ("narx", "narxi", "qancha", "narxlar", "price", "cost", "сколько", "цена", "стоимость"),
    "address": ("manzil", "qayerda", "adres", "address", "where", "адрес", "где"),
    "hours": ("ish vaqti", "soat", "qachon", "jadval", "hours", "когда", "время"),
    "contact": ("telefon", "raqam", "aloqa", "phone", "contact", "телефон", "контакт"),
    "discount": ("chegirma", "skidka", "discount", "скидка"),
}

# Owner-only commands. Non-admins get the normal help text, so the commands stay hidden.
ADMIN_COMMANDS = frozenset({"admin", "stats", "users", "grant", "revoke", "refund", "ban", "unban", "feedbacks", "payments"})

FEEDBACK_MAX_CHARS = 1000
FEEDBACK_KEEP = 500
PAYMENT_LOG_KEEP = 1000

NEW_TEXTS: dict[str, dict[str, str]] = {
    "uz": {
        "setup_intro": "🧭 Ma'lumot ustasi. Savollarga birma-bir javob bering. Kerak bo'lmasa '-' yozing. Menyudan boshqa tugma bossangiz, ustа to'xtaydi.",
        "setup_q0": "1/6. Siz kimsiz yoki nima qilasiz? (masalan: ingliz tili o'quv markazi, usta, do'kon)",
        "setup_q1": "2/6. Asosiy narxlar qancha? (masalan: oylik 400 000 so'm)",
        "setup_q2": "3/6. Manzil qayerda?",
        "setup_q3": "4/6. Ish vaqti qanday? (masalan: Du-Ju 9:00-18:00)",
        "setup_q4": "5/6. Aloqa uchun telefon yoki username?",
        "setup_q5": "6/6. Boshqa muhim ma'lumot bormi? (chegirma, yo'l-yo'riq va h.k.). Yo'q bo'lsa '-' yozing.",
        "setup_l0": "Faoliyat",
        "setup_l1": "Narxlar",
        "setup_l2": "Manzil",
        "setup_l3": "Ish vaqti",
        "setup_l4": "Aloqa",
        "setup_l5": "Qo'shimcha",
        "setup_empty": "Javob yozing yoki '-' deb yozing.",
        "setup_done": "✅ Ma'lumot saqlandi. Bot endi shu asosda javob beradi. Keyin tahrirlash: /info",
        "guide": (
            "📖 Qo'llanma\n\n"
            "1. Ulash: Telegram → Sozlamalar → Telegram Business → Chatbotlar. Botni tanlang va javob yozish ruxsatini bering.\n"
            "2. Ma'lumot: /setup (savollar bilan yo'naltirilgan kiritish) yoki 📝 Ma'lumotlar.\n"
            "3. Rejim: ⚙️ Rejim. Avval tasdiqlash (xavfsiz), avtomatik yoki o'chirilgan.\n"
            "4. Bot bilmagan savolni egasiga yuboradi. O'zingiz javob yozsangiz, bot 10 daqiqa jim turadi.\n"
            "5. Holat: /status. Kunlik hisobot: /report.\n"
            "6. Premium: /premium. Tayyor javoblar: /faq. Profil, ish vaqti va uslub uchun: /tools.\n"
            "7. Taklif yoki xato bo'lsa: /feedback."
        ),
        "faq_intro": "⚡ Tayyor savollar (Premium). Mavzuni tanlang, so'ng javobni yozing. Bot mijozlarga shu javobni o'zi beradi.",
        "faq_price": "💰 Narx",
        "faq_address": "📍 Manzil",
        "faq_hours": "🕒 Ish vaqti",
        "faq_contact": "📞 Aloqa",
        "faq_discount": "🏷 Chegirma",
        "faq_ask": "Bu savolga javobni yozing:",
        "faq_saved": "✅ Saqlandi. Bot shu savolga endi o'zi javob beradi.",
        "faq_full": "Tayyor javoblar limiti to'lgan ({limit}). /quick del bilan ortiqchasini o'chiring.",
        "feedback_ask": "💬 Fikringizni yozing: taklif, shikoyat yoki xato. Keyingi xabaringiz jamoaga yetadi.",
        "feedback_thanks": "Rahmat! Fikringiz qabul qilindi.",
        "feedback_long": "Fikr 1000 belgidan oshmasin. Qisqaroq yozing.",
        "tools": (
            "🧰 Qulayliklar\n\n"
            "Bepul:\n/setup — ma'lumot ustasi\n/guide — to'liq qo'llanma\n/feedback — taklif yoki xato\n\n"
            "Premium:\n/faq — tayyor savollar\n👤 /name, /bio, /photo, /biotime\n⏰ /hours — ish vaqti\n"
            "⚡ /quick — tayyor javoblar\n🎨 /style — javob uslubi\n📈 /report — bugungi hisobot"
        ),
    },
    "ru": {
        "setup_intro": "🧭 Мастер данных. Отвечайте на вопросы по очереди. Если не нужно, напишите '-'. Если нажмёте другую кнопку меню, мастер остановится.",
        "setup_q0": "1/6. Кто вы и чем занимаетесь? (например: курсы английского, мастер, магазин)",
        "setup_q1": "2/6. Какие основные цены? (например: 400 000 сум в месяц)",
        "setup_q2": "3/6. Где находитесь?",
        "setup_q3": "4/6. Какие часы работы? (например: Пн-Пт 9:00-18:00)",
        "setup_q4": "5/6. Телефон или username для связи?",
        "setup_q5": "6/6. Есть ещё важная информация? (скидки, как добраться и т.д.). Если нет, напишите '-'.",
        "setup_l0": "Деятельность",
        "setup_l1": "Цены",
        "setup_l2": "Адрес",
        "setup_l3": "Часы работы",
        "setup_l4": "Контакты",
        "setup_l5": "Дополнительно",
        "setup_empty": "Напишите ответ или '-'.",
        "setup_done": "✅ Данные сохранены. Бот будет отвечать на их основе. Изменить: /info",
        "guide": (
            "📖 Инструкция\n\n"
            "1. Подключение: Telegram → Настройки → Telegram Business → Чат-боты. Выберите бота и разрешите отвечать.\n"
            "2. Данные: /setup (пошаговый ввод) или 📝 Информация.\n"
            "3. Режим: ⚙️ Режим. Сначала подтверждение (безопасно), автоматический или выключен.\n"
            "4. Если бот не знает ответа, он передаст вопрос вам. Если вы сами ответили, бот молчит 10 минут.\n"
            "5. Статус: /status. Ежедневный отчёт: /report.\n"
            "6. Premium: /premium. Готовые ответы: /faq. Профиль, часы и стиль: /tools.\n"
            "7. Предложения или ошибки: /feedback."
        ),
        "faq_intro": "⚡ Готовые ответы (Premium). Выберите тему и напишите ответ. Бот будет сам отвечать клиентам этим текстом.",
        "faq_price": "💰 Цена",
        "faq_address": "📍 Адрес",
        "faq_hours": "🕒 Часы работы",
        "faq_contact": "📞 Контакты",
        "faq_discount": "🏷 Скидки",
        "faq_ask": "Напишите ответ на этот вопрос:",
        "faq_saved": "✅ Сохранено. Бот теперь сам отвечает на этот вопрос.",
        "faq_full": "Лимит готовых ответов заполнен ({limit}). Удалите лишние через /quick del.",
        "feedback_ask": "💬 Напишите отзыв: предложение, жалобу или ошибку. Следующее сообщение дойдёт до команды.",
        "feedback_thanks": "Спасибо! Ваш отзыв принят.",
        "feedback_long": "Отзыв не длиннее 1000 символов. Напишите короче.",
        "tools": (
            "🧰 Функции\n\n"
            "Бесплатно:\n/setup — мастер данных\n/guide — полная инструкция\n/feedback — предложение или ошибка\n\n"
            "Premium:\n/faq — готовые ответы\n👤 /name, /bio, /photo, /biotime\n⏰ /hours — часы работы\n"
            "⚡ /quick — готовые ответы\n🎨 /style — стиль ответов\n📈 /report — отчёт за день"
        ),
    },
    "en": {
        "setup_intro": "🧭 Setup wizard. Answer the questions one by one. Write '-' to skip. Pressing another menu button stops the wizard.",
        "setup_q0": "1/6. Who are you and what do you do? (e.g. English courses, a repair shop, a store)",
        "setup_q1": "2/6. What are the main prices? (e.g. 400 000 UZS per month)",
        "setup_q2": "3/6. Where are you located?",
        "setup_q3": "4/6. What are your working hours? (e.g. Mon-Fri 9:00-18:00)",
        "setup_q4": "5/6. Phone number or username for contact?",
        "setup_q5": "6/6. Anything else important? (discounts, directions, etc.). Write '-' if nothing.",
        "setup_l0": "Business",
        "setup_l1": "Prices",
        "setup_l2": "Address",
        "setup_l3": "Working hours",
        "setup_l4": "Contact",
        "setup_l5": "Additional",
        "setup_empty": "Write an answer or '-'.",
        "setup_done": "✅ Saved. The bot will answer based on this now. Edit later with /info",
        "guide": (
            "📖 Guide\n\n"
            "1. Connect: Telegram → Settings → Telegram Business → Chatbots. Choose the bot and allow it to reply.\n"
            "2. Information: /setup (guided questions) or 📝 Information.\n"
            "3. Mode: ⚙️ Mode. Confirm first (safest), automatic, or off.\n"
            "4. If the bot does not know an answer, it forwards the question to you. If you reply yourself, the bot stays quiet for 10 minutes.\n"
            "5. Status: /status. Daily report: /report.\n"
            "6. Premium: /premium. Ready answers: /faq. Profile, hours and style: /tools.\n"
            "7. Suggestions or bugs: /feedback."
        ),
        "faq_intro": "⚡ Ready answers (Premium). Pick a topic, then write the answer. The bot will give customers this answer itself.",
        "faq_price": "💰 Price",
        "faq_address": "📍 Address",
        "faq_hours": "🕒 Hours",
        "faq_contact": "📞 Contact",
        "faq_discount": "🏷 Discounts",
        "faq_ask": "Write the answer to this question:",
        "faq_saved": "✅ Saved. The bot now answers this question by itself.",
        "faq_full": "The ready-answer limit is full ({limit}). Remove some with /quick del.",
        "feedback_ask": "💬 Write your feedback: a suggestion, a complaint or a bug. Your next message reaches the team.",
        "feedback_thanks": "Thank you! Your feedback was received.",
        "feedback_long": "Feedback must be at most 1000 characters. Please shorten it.",
        "tools": (
            "🧰 Tools\n\n"
            "Free:\n/setup — setup wizard\n/guide — full guide\n/feedback — suggestion or bug\n\n"
            "Premium:\n/faq — ready answers\n👤 /name, /bio, /photo, /biotime\n⏰ /hours — working hours\n"
            "⚡ /quick — ready-made answers\n🎨 /style — reply style\n📈 /report — today's report"
        ),
    },
}


# Buttons for the draft and question screens. Every language has every key (checked in tests).
FEATURE_TEXTS: dict[str, dict[str, str]] = {
    "uz": {
        "b_edit": "✏️ Tahrirlash",
        "ask_edit": "Javobning yangi matnini yozing:",
        "b_mute_chat": "🔇 Bu mijozga 24 soat jim",
        "muted_done": "🔇 Bu chat {hours} soatga jim. Siz o'zingiz javob yozishingiz mumkin. Qayta yoqish uchun tugma:",
        "b_unmute": "🔊 Qayta yoqish",
        "b_muted": "🔇 Jim chatlar ({count})",
        "muted_panel": "🔇 Bot jim turgan chatlar. Qayta yoqish uchun bosing:",
        "muted_empty": "Hozir jim turgan chat yo'q.",
        "b_questions": "❓ Javob kutilayotganlar ({count})",
        "questions_panel": "❓ Javob kutayotgan savollar. Javob berish uchun birini tanlang, 🗑 bilan o'chiring:",
        "questions_empty": "Javob kutayotgan savol yo'q ✅",
        "b_answer": "📝 Javob yozish",
        "ask_answer_q": "{who}: «{message}»\n\nJavobingizni yozing. U mijozga yuboriladi:",
        "answer_sent": "✅ Javob yuborildi.",
        "b_mode": "⚙️ Javob rejimi",
        "b_pause_quick": "⏸ 1 soat pauza",
    },
    "ru": {
        "b_edit": "✏️ Изменить",
        "ask_edit": "Напишите новый текст ответа:",
        "b_mute_chat": "🔇 Молчать с клиентом 24 ч",
        "muted_done": "🔇 Этот чат на паузе {hours} ч. Можете ответить сами. Кнопка, чтобы включить бота снова:",
        "b_unmute": "🔊 Включить снова",
        "b_muted": "🔇 Чаты на паузе ({count})",
        "muted_panel": "🔇 Чаты, где бот молчит. Нажмите, чтобы включить снова:",
        "muted_empty": "Сейчас нет чатов на паузе.",
        "b_questions": "❓ Ждут ответа ({count})",
        "questions_panel": "❓ Вопросы, ждущие ответа. Выберите один, 🗑 — удалить:",
        "questions_empty": "Нет вопросов, ждущих ответа ✅",
        "b_answer": "📝 Ответить",
        "ask_answer_q": "{who}: «{message}»\n\nНапишите ответ. Он уйдёт клиенту:",
        "answer_sent": "✅ Ответ отправлен.",
        "b_mode": "⚙️ Режим ответов",
        "b_pause_quick": "⏸ Пауза 1 час",
    },
    "en": {
        "b_edit": "✏️ Edit",
        "ask_edit": "Write the new reply text:",
        "b_mute_chat": "🔇 Stay silent with this customer 24h",
        "muted_done": "🔇 This chat is paused for {hours} h. You can reply yourself. Button to turn the bot back on:",
        "b_unmute": "🔊 Turn back on",
        "b_muted": "🔇 Paused chats ({count})",
        "muted_panel": "🔇 Chats where the bot is silent. Tap to turn it back on:",
        "muted_empty": "No chats are paused right now.",
        "b_questions": "❓ Waiting for an answer ({count})",
        "questions_panel": "❓ Questions waiting for an answer. Pick one to reply, 🗑 to remove:",
        "questions_empty": "No questions waiting for an answer ✅",
        "b_answer": "📝 Reply",
        "ask_answer_q": "{who}: «{message}»\n\nWrite your reply. It is sent to the customer:",
        "answer_sent": "✅ Reply sent.",
        "b_mode": "⚙️ Reply mode",
        "b_pause_quick": "⏸ Pause 1 hour",
    },
}
for _lang, _table in FEATURE_TEXTS.items():
    NEW_TEXTS[_lang].update(_table)
