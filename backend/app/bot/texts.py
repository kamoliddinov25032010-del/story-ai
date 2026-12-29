"""Bot texts (plain text only) in Uzbek, Russian and English."""
from __future__ import annotations

TEXTS: dict[str, dict[str, str]] = {
    'uz': {
        'welcome': "Salom, {name}! 👋\nMen shaxsiy chatlaringizga siz yozgan ma'lumot asosida javob beraman.\n\n1) 📚 Bot bilimi bo'limida o'zingiz yoki o'quv markazingiz haqida yozing.\n2) Telegram → Sozlamalar → Telegram Business → Chatbotlar (yoki Profilni tahrirlash → Chatni avtomatlashtirish) bo'limiga bot username'ini kiriting va javob yozishga ruxsat bering.\n3) Rejimni tanlang.\n\nDiqqat: mijoz xabarlari javob tayyorlash uchun AI xizmatiga yuboriladi.",
        'help': "/chat · /quiz · /kurs · /info · /mode · /status · /premium · /language · /paysupport\nBot faqat siz yozgan ma'lumotga tayanadi. Bilmasa, sizga xabar beradi.",
        'use_menu': 'Menyudan tanlang 👇',
        'ask_info': "Kurslar, narxlar, jadval, manzil, telefon va ko'p so'raladigan savollarga javoblarni bitta xabarda yozib yuboring.",
        'info_current': "\n\nHozirgi ma'lumot:\n{info}",
        'info_saved': '✅ Saqlandi.',
        'info_length': "Matn 20 dan {limit} belgigacha bo'lishi kerak.",
        'mode_prompt': 'Javob rejimini tanlang:',
        'mode_draft': 'Avval men tasdiqlayman',
        'mode_auto': 'Avtomatik javob',
        'mode_off': "O'chirilgan",
        'mode_set': 'Rejim: {mode}',
        'status': "Akkaunt ulangan: {connected}\nRejim: {mode}\nMa'lumot kiritilgan: {info}\nTarif: {plan}\nBugungi javoblar: {used}/{limit}",
        'yes': 'ha',
        'no': "yo'q",
        'premium': "⭐ Premium, {days} kun: {stars} Stars\n• kuniga 500 ta javob (bepulda 30 ta)\n• 8000 belgigacha ma'lumot (bepulda 1500)\n• profil: ism, bio, rasm, bio jadvali\n• ish vaqti, tayyor javoblar, javob uslubi, kunlik hisobot",
        'buy': 'Sotib olish: {stars} ⭐',
        'invoice': '{days} kunlik Premium',
        'premium_on': '🎉 Premium {days} kunga yoqildi.',
        'paysupport': "To'lov bo'yicha savollar: {contact}",
        'no_contact': 'bot administratori',
        'language_prompt': 'Tilni tanlang:',
        'language_set': "Til o'zgartirildi ✅",
        'banned': 'Hisobingiz cheklangan.',
        'expired': 'Bu tugma eskirgan.',
        'connected': "✅ Akkaunt ulandi. 📚 Bot bilimi bo'limida ma'lumot kiriting va rejimni tanlang.",
        'connected_no_rights': 'Akkaunt ulandi, lekin javob yozishga ruxsat berilmagan. Telegram sozlamalarida ruxsatni yoqing.',
        'disconnected': 'Akkaunt uzildi.',
        'not_connected': "Akkaunt ulanmagan yoki ruxsat yo'q.",
        'draft': '💬 {who}:\n{message}\n\n✍️ Taklif qilingan javob:\n{reply}',
        'send': '✅ Yuborish',
        'drop': '❌ Kerak emas',
        'draft_sent': 'Yuborildi.',
        'draft_dropped': 'Bekor qilindi.',
        'needs_you': "❗ {who} ga o'zingiz javob bering:\n{message}",
        'quota': 'Bugungi javob limiti tugadi. /premium',
        'ai_down': "AI xizmati javob bermayapti. Mijozlarga o'zingiz javob bering.",
        'tools': "🧰 Premium qulayliklar\n\n👤 Profil\n/name Ism | Familiya\n/bio matn (o'chirish: /bio -)\n/photo — keyin rasm yuboring\n/biotime — bio ish vaqtiga qarab almashadi\n\n⏰ /hours — ish vaqti\n⚡ /quick — tayyor javoblar\n🎨 /style — javob uslubi\n📈 /report — bugungi hisobot (21:00 da o'zi ham keladi)",
        'premium_only': 'Bu qulaylik faqat Premiumda.',
        'no_right': "Ruxsat yo'q. Telegram → Chatni avtomatlashtirish bo'limida botga profilni tahrirlash ruxsatini yoqing (yoqilgan bo'lsa, o'chirib qayta yoqing).",
        'send_photo': 'Profil uchun rasm yuboring.',
        'name_usage': 'Masalan: /name Ali | Valiyev',
        'bio_usage': "Masalan: /bio Ingliz tili kurslari (ko'pi bilan {limit} belgi)",
        'biotime_usage': "/biotime work Ishdaman\n/biotime off Ertaga javob beraman\n/biotime stop\nKo'pi bilan {limit} belgi. Ish vaqti: /hours",
        'biotime_off': "Bio jadvali o'chirildi.",
        'biotime_needs': 'Saqlandi. Ishlashi uchun /hours ni kiriting va botga bio ruxsatini bering.',
        'saved': '✅ Saqlandi.',
        'profile_done': '✅ Profil yangilandi.',
        'profile_failed': "Profilni o'zgartirib bo'lmadi. Ruxsatlarni tekshiring yoki keyinroq urinib ko'ring.",
        'hours_usage': "Masalan: /hours 09:00-18:00\nO'chirish: /hours off",
        'hours_when': 'Qachon javob berayin?',
        'when_inside': 'Faqat ish vaqtida',
        'when_outside': 'Faqat ish vaqtidan tashqarida',
        'when_always': 'Har doim',
        'quick_usage': "Qo'shish: /quick narx = Kurs 400 000 so'm\nO'chirish: /quick del narx\n\n{items}",
        'quick_bad': "Kalit so'z {key}, javob {answer} belgigacha bo'lsin.",
        'quick_full': "Ko'pi bilan {limit} ta tayyor javob.",
        'quick_missing': "Bunday kalit so'z yo'q.",
        'style_prompt': 'Javob uslubini tanlang:',
        'tone_normal': 'Oddiy',
        'tone_formal': 'Rasmiy',
        'tone_friendly': "Do'stona",
        'tone_short': 'Qisqa',
        'report': '📈 Bugun yuborilgan javoblar: {answered}\n\nJavobsiz qolgan savollar (oxirgilari):\n{questions}',
    },
    'ru': {
        'welcome': 'Привет, {name}! 👋\nЯ отвечаю в ваших личных чатах на основе информации, которую вы напишете.\n\n1) В разделе 📚 Что знает бот напишите о себе или об учебном центре.\n2) Telegram → Настройки → Telegram для бизнеса → Чат-боты (или Изменить профиль → Автоматизация чатов): укажите username бота и разрешите отвечать.\n3) Выберите режим.\n\nВнимание: сообщения клиентов отправляются в AI-сервис для подготовки ответа.',
        'help': '/chat · /quiz · /kurs · /info · /mode · /status · /premium · /language · /paysupport\nБот опирается только на вашу информацию. Если не знает, сообщит вам.',
        'use_menu': 'Выберите в меню 👇',
        'ask_info': 'Одним сообщением напишите курсы, цены, расписание, адрес, телефон и ответы на частые вопросы.',
        'info_current': '\n\nТекущая информация:\n{info}',
        'info_saved': '✅ Сохранено.',
        'info_length': 'Текст должен быть от 20 до {limit} символов.',
        'mode_prompt': 'Выберите режим ответов:',
        'mode_draft': 'Сначала я подтверждаю',
        'mode_auto': 'Автоответ',
        'mode_off': 'Выключен',
        'mode_set': 'Режим: {mode}',
        'status': 'Аккаунт подключён: {connected}\nРежим: {mode}\nИнформация заполнена: {info}\nТариф: {plan}\nОтветов сегодня: {used}/{limit}',
        'yes': 'да',
        'no': 'нет',
        'premium': '⭐ Premium на {days} дней: {stars} Stars\n• 500 ответов в день (бесплатно 30)\n• до 8000 символов информации (бесплатно 1500)\n• профиль: имя, bio, фото, расписание bio\n• рабочие часы, готовые ответы, стиль, отчёт за день',
        'buy': 'Купить: {stars} ⭐',
        'invoice': 'Premium на {days} дней',
        'premium_on': '🎉 Premium включён на {days} дней.',
        'paysupport': 'Вопросы по оплате: {contact}',
        'no_contact': 'администратор бота',
        'language_prompt': 'Выберите язык:',
        'language_set': 'Язык изменён ✅',
        'banned': 'Ваш аккаунт ограничен.',
        'expired': 'Эта кнопка устарела.',
        'connected': '✅ Аккаунт подключён. Заполните раздел 📚 Что знает бот и выберите режим.',
        'connected_no_rights': 'Аккаунт подключён, но нет права отвечать. Включите его в настройках Telegram.',
        'disconnected': 'Аккаунт отключён.',
        'not_connected': 'Аккаунт не подключён или нет прав.',
        'draft': '💬 {who}:\n{message}\n\n✍️ Предлагаемый ответ:\n{reply}',
        'send': '✅ Отправить',
        'drop': '❌ Не нужно',
        'draft_sent': 'Отправлено.',
        'draft_dropped': 'Отменено.',
        'needs_you': '❗ Ответьте сами, {who}:\n{message}',
        'quota': 'Дневной лимит ответов исчерпан. /premium',
        'ai_down': 'AI-сервис не отвечает. Ответьте клиентам сами.',
        'tools': '🧰 Функции Premium\n\n👤 Профиль\n/name Имя | Фамилия\n/bio текст (убрать: /bio -)\n/photo — затем отправьте фото\n/biotime — bio меняется по рабочим часам\n\n⏰ /hours — рабочие часы\n⚡ /quick — готовые ответы\n🎨 /style — стиль ответов\n📈 /report — отчёт за день (в 21:00 приходит сам)',
        'premium_only': 'Эта функция только в Premium.',
        'no_right': 'Нет разрешения. Telegram → Автоматизация чатов: разрешите боту редактировать профиль (если уже включено, выключите и включите снова).',
        'send_photo': 'Отправьте фото для профиля.',
        'name_usage': 'Пример: /name Али | Валиев',
        'bio_usage': 'Пример: /bio Курсы английского (до {limit} символов)',
        'biotime_usage': '/biotime work На работе\n/biotime off Отвечу завтра\n/biotime stop\nДо {limit} символов. Рабочие часы: /hours',
        'biotime_off': 'Расписание bio выключено.',
        'biotime_needs': 'Сохранено. Чтобы заработало, задайте /hours и разрешите боту менять bio.',
        'saved': '✅ Сохранено.',
        'profile_done': '✅ Профиль обновлён.',
        'profile_failed': 'Не удалось изменить профиль. Проверьте разрешения или попробуйте позже.',
        'hours_usage': 'Пример: /hours 09:00-18:00\nВыключить: /hours off',
        'hours_when': 'Когда отвечать?',
        'when_inside': 'Только в рабочие часы',
        'when_outside': 'Только вне рабочих часов',
        'when_always': 'Всегда',
        'quick_usage': 'Добавить: /quick цена = Курс 400 000 сум\nУдалить: /quick del цена\n\n{items}',
        'quick_bad': 'Ключевое слово до {key}, ответ до {answer} символов.',
        'quick_full': 'Не больше {limit} готовых ответов.',
        'quick_missing': 'Такого ключевого слова нет.',
        'style_prompt': 'Выберите стиль ответов:',
        'tone_normal': 'Обычный',
        'tone_formal': 'Деловой',
        'tone_friendly': 'Дружеский',
        'tone_short': 'Краткий',
        'report': '📈 Ответов отправлено сегодня: {answered}\n\nВопросы без ответа (последние):\n{questions}',
    },
    'en': {
        'welcome': "Hi, {name}! 👋\nI answer your private chats using the information you give me.\n\n1) In 📚 Bot knowledge, describe yourself or your learning centre.\n2) Telegram → Settings → Telegram Business → Chatbots (or Edit profile → Chat automation): enter the bot's username and allow it to reply.\n3) Choose a mode.\n\nNote: customers' messages are sent to an AI service to prepare replies.",
        'help': '/chat · /quiz · /kurs · /info · /mode · /status · /premium · /language · /paysupport\nThe bot relies only on your information and tells you when it cannot answer.',
        'use_menu': 'Pick from the menu 👇',
        'ask_info': 'Send one message with courses, prices, timetable, address, phone and answers to common questions.',
        'info_current': '\n\nCurrent information:\n{info}',
        'info_saved': '✅ Saved.',
        'info_length': 'The text must be 20 to {limit} characters.',
        'mode_prompt': 'Choose the reply mode:',
        'mode_draft': 'I approve first',
        'mode_auto': 'Auto reply',
        'mode_off': 'Off',
        'mode_set': 'Mode: {mode}',
        'status': 'Account connected: {connected}\nMode: {mode}\nInformation filled in: {info}\nPlan: {plan}\nReplies today: {used}/{limit}',
        'yes': 'yes',
        'no': 'no',
        'premium': '⭐ Premium, {days} days: {stars} Stars\n• 500 replies a day (30 free)\n• up to 8000 characters of information (1500 free)\n• profile: name, bio, photo, bio schedule\n• work hours, ready-made answers, reply style, daily report',
        'buy': 'Buy: {stars} ⭐',
        'invoice': 'Premium for {days} days',
        'premium_on': '🎉 Premium is on for {days} days.',
        'paysupport': 'Payment questions: {contact}',
        'no_contact': 'the bot administrator',
        'language_prompt': 'Choose your language:',
        'language_set': 'Language changed ✅',
        'banned': 'Your account is restricted.',
        'expired': 'This button has expired.',
        'connected': '✅ Account connected. Add your 📝 information and choose a mode.',
        'connected_no_rights': 'Connected, but the bot may not reply. Enable that in Telegram settings.',
        'disconnected': 'Account disconnected.',
        'not_connected': 'The account is not connected or the permission is missing.',
        'draft': '💬 {who}:\n{message}\n\n✍️ Suggested reply:\n{reply}',
        'send': '✅ Send',
        'drop': '❌ Discard',
        'draft_sent': 'Sent.',
        'draft_dropped': 'Discarded.',
        'needs_you': '❗ Please answer {who} yourself:\n{message}',
        'quota': "Today's reply limit is used up. /premium",
        'ai_down': 'The AI service is not responding. Please answer customers yourself.',
        'tools': "🧰 Premium tools\n\n👤 Profile\n/name First | Last\n/bio text (clear: /bio -)\n/photo — then send a picture\n/biotime — bio follows your work hours\n\n⏰ /hours — work hours\n⚡ /quick — ready-made answers\n🎨 /style — reply style\n📈 /report — today's report (also sent at 21:00)",
        'premium_only': 'This feature is Premium only.',
        'no_right': 'No permission. In Telegram → Chat automation, allow the bot to edit your profile (if already on, turn it off and on again).',
        'send_photo': 'Send a picture for your profile.',
        'name_usage': 'Example: /name Ali | Valiyev',
        'bio_usage': 'Example: /bio English courses (up to {limit} characters)',
        'biotime_usage': '/biotime work At work\n/biotime off I will reply tomorrow\n/biotime stop\nUp to {limit} characters. Work hours: /hours',
        'biotime_off': 'Bio schedule is off.',
        'biotime_needs': 'Saved. To make it work, set /hours and allow the bot to edit your bio.',
        'saved': '✅ Saved.',
        'profile_done': '✅ Profile updated.',
        'profile_failed': 'Could not change the profile. Check the permissions or try later.',
        'hours_usage': 'Example: /hours 09:00-18:00\nTurn off: /hours off',
        'hours_when': 'When should I reply?',
        'when_inside': 'Only in work hours',
        'when_outside': 'Only outside work hours',
        'when_always': 'Always',
        'quick_usage': 'Add: /quick price = The course is 400 000 UZS\nDelete: /quick del price\n\n{items}',
        'quick_bad': 'Keyword up to {key}, answer up to {answer} characters.',
        'quick_full': 'At most {limit} ready-made answers.',
        'quick_missing': 'No such keyword.',
        'style_prompt': 'Choose the reply style:',
        'tone_normal': 'Normal',
        'tone_formal': 'Formal',
        'tone_friendly': 'Friendly',
        'tone_short': 'Short',
        'report': '📈 Replies sent today: {answered}\n\nUnanswered questions (latest):\n{questions}',
    },
}

MENU = {
    'uz': {'info': "📝 Ma'lumotlar", 'mode': '⚙️ Rejim', 'status': '📊 Holat', 'premium': '⭐ Premium', 'tools': '🧰 Qulayliklar', 'language': '🌐 Til', 'help': '❓ Yordam'},
    'ru': {'info': '📝 Информация', 'mode': '⚙️ Режим', 'status': '📊 Статус', 'premium': '⭐ Премиум', 'tools': '🧰 Функции', 'language': '🌐 Язык', 'help': '❓ Помощь'},
    'en': {'info': '📝 Information', 'mode': '⚙️ Mode', 'status': '📊 Status', 'premium': '⭐ Premium', 'tools': '🧰 Tools', 'language': '🌐 Language', 'help': '❓ Help'},
}

LANGUAGE_NAMES = {"uz": "O'zbekcha", "ru": "Русский", "en": "English"}
PLAN_NAMES = {"free": "Free", "start": "Start", "plus": "Pro", "pro": "Premium", "business": "Business"}


from app.bot.extras import NEW_TEXTS  # noqa: E402  (merged here so every language has every key)

for _lang, _table in NEW_TEXTS.items():
    TEXTS[_lang].update(_table)


from app.bot.ui_texts import ADMIN_LABEL, MENU_LABELS, PREVIOUS_LABELS, ROWS  # noqa: E402

for _i, _lang in enumerate(("uz", "ru", "en")):
    TEXTS[_lang].update({key: row[_i] for key, row in ROWS.items()})
    MENU[_lang] = {action: labels[_i] for action, labels in MENU_LABELS.items()}
from app.bot.agent_texts import AGENT_TEXTS  # noqa: E402

for _lang, _table in AGENT_TEXTS.items():
    TEXTS[_lang].update(_table)
# labels of keyboards sent before this version keep working
_OLD_LABELS = {"🧰 Qulayliklar": "tools", "🧰 Функции": "tools", "🧰 Tools": "tools", **PREVIOUS_LABELS}


def t(lang: str, key: str, **kwargs) -> str:
    return (TEXTS.get(lang) or TEXTS["uz"])[key].format(**kwargs)


def menu_action(text: str) -> str | None:
    """Map a main-menu button label (any language) to its action."""
    if text in ADMIN_LABEL.values():
        return "admin"
    if text in _OLD_LABELS:
        return _OLD_LABELS[text]
    for labels in MENU.values():
        for action, label in labels.items():
            if text == label:
                return action
    return None


from app.bot.fun_texts import FUN_TEXTS  # noqa: E402  (imported last: fun.py imports t from here)

for _lang, _table in FUN_TEXTS.items():
    TEXTS[_lang].update(_table)
