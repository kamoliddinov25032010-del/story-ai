"""Bot texts in Uzbek (Latin), Russian and English, plus pure formatting helpers.

Plain text only (no parse mode) on purpose: user-generated titles are shown in
/history and must never be interpreted as markup.
"""
from __future__ import annotations

SLOGAN = {"uz": "Yarat. Top. Ulash.", "ru": "Создавай. Находи. Делись.", "en": "Create. Discover. Share."}

TEXTS: dict[str, dict[str, str]] = {
    "uz": {
        "history_header": "Oxirgi natijalaringiz:",
        "premium": "Tariflar (test narxlar, oyiga):\n• Pro: {pro} so'm\n• Business: {business} so'm\nTo'lov hozircha yoqilmagan, tez orada qo'shiladi.",
        "language_prompt": "Tilni tanlang:",
        "language_set": "Til o'zgartirildi: O'zbekcha ✅",
        "settings": "Sozlamalar\nTil: {language}\nTarif: {plan}\nBugungi foydalanish:\n{usage}",
        "banned": "Hisobingiz vaqtincha cheklangan.",
        "error": "Xatolik yuz berdi. Keyinroq urinib ko'ring.",
        "slow_down": "Juda tez. Biroz kuting.",
    },
    "ru": {
        "history_header": "Ваши последние результаты:",
        "premium": "Тарифы (тестовые цены, в месяц):\n• Pro: {pro} сум\n• Business: {business} сум\nОплата пока не включена, скоро появится.",
        "language_prompt": "Выберите язык:",
        "language_set": "Язык изменён: Русский ✅",
        "settings": "Настройки\nЯзык: {language}\nТариф: {plan}\nИспользование сегодня:\n{usage}",
        "banned": "Ваш аккаунт временно ограничен.",
        "error": "Произошла ошибка. Попробуйте позже.",
        "slow_down": "Слишком быстро. Подождите немного.",
    },
    "en": {
        "history_header": "Your latest results:",
        "premium": "Plans (test prices, per month):\n• Pro: {pro} UZS\n• Business: {business} UZS\nPayments are not enabled yet; they are coming soon.",
        "language_prompt": "Choose your language:",
        "language_set": "Language changed: English ✅",
        "settings": "Settings\nLanguage: {language}\nPlan: {plan}\nUsage today:\n{usage}",
        "banned": "Your account is temporarily restricted.",
        "error": "Something went wrong. Please try again later.",
        "slow_down": "Too fast. Please wait a moment.",
    },
}

LANGUAGE_NAMES = {"uz": "O'zbekcha", "ru": "Русский", "en": "English"}
PLAN_NAMES = {"free": "Free", "pro": "Pro", "business": "Business"}


def t(lang: str, key: str, **kwargs) -> str:
    table = TEXTS.get(lang) or TEXTS["uz"]
    return table[key].format(**kwargs)


_FLOW_TEXTS = {'uz': {'welcome': "Salom, {name}! 👋\nStory AI: g'oyalar, matnlar, rasmlar va video havolalari shu yerda, chatda.\n{slogan}", 'menu': 'Pastdagi menyudan tanlang 👇', 'history_empty': "Hozircha saqlangan natija yo'q.", 'help': "Menyudan bo'limni tanlang va savollarga javob bering.\n/ideas · /text · /image · /video · /history · /settings · /language · /premium · /cancel", 'cancelled': 'Bekor qilindi.', 'ask_category': "Qaysi turdagi story g'oyalari kerak?", 'ask_idea_topic': 'Mavzuni yozing:', 'skip': "O'tkazib yuborish", 'ask_kind': 'Qanday matn kerak?', 'ask_style': 'Uslubni tanlang:', 'ask_text_topic': "Matn nima haqida bo'lsin? Yozib yuboring:", 'ask_image_style': 'Rasm uslubini tanlang:', 'ask_ratio': "O'lchamni tanlang:", 'ask_image_prompt': 'Qanday rasm kerak? Tasvirlab yozing:', 'ask_video': 'Qanday video qidiramiz? Yozib yuboring (chiqish: /cancel).', 'need_text': 'Iltimos, matn yuboring.', 'bad_input': 'Juda qisqa yoki juda uzun. Qaytadan yozing.', 'busy': "Oldingi so'rov hali bajarilyapti, biroz kuting.", 'working': '⏳ Tayyorlayapman...', 'working_image': '⏳ Rasm chizilyapti, bu 1–2 daqiqa olishi mumkin...', 'done': '✅ Tayyor', 'again': '🔁 Yana yaratish', 'no_videos': "Hech narsa topilmadi. Boshqa so'z bilan urinib ko'ring.", 'video_note': 'Videolar mualliflariga tegishli, havolalar asl manbaga olib boradi.', 'quota': "Tarifingiz bo'yicha bugungi limit tugadi. Ertaga urinib ko'ring yoki /premium.", 'unavailable': "Xizmat hozir ishlamayapti. Birozdan so'ng urinib ko'ring. Limitingiz sarflanmadi.", 'not_configured': "Bu bo'lim hali sozlanmagan.", 'not_found': 'Topilmadi.', 'deleted': "O'chirildi.", 'delete': "🗑 O'chirish", 'expired': 'Bu tugma eskirgan. Menyudan qaytadan boshlang.', 'image_failed_timeout': "Rasm juda uzoq yaratildi. Qayta urinib ko'ring. Limitingiz sarflanmadi.", 'image_failed_provider_error': 'Rasm xizmati ishlamayapti. Limitingiz sarflanmadi.', 'image_failed_invalid_image': 'Rasm yaroqsiz chiqdi. Limitingiz sarflanmadi.', 'image_failed_internal_error': 'Xatolik yuz berdi. Limitingiz sarflanmadi.'},
 'ru': {'welcome': 'Привет, {name}! 👋\nStory AI: идеи, тексты, изображения и ссылки на видео прямо в чате.\n{slogan}', 'menu': 'Выберите раздел в меню ниже 👇', 'history_empty': 'Сохранённых результатов пока нет.', 'help': 'Выберите раздел в меню и отвечайте на вопросы.\n/ideas · /text · /image · /video · /history · /settings · /language · /premium · /cancel', 'cancelled': 'Отменено.', 'ask_category': 'Какие идеи для сторис нужны?', 'ask_idea_topic': 'Напишите тему:', 'skip': 'Пропустить', 'ask_kind': 'Какой текст нужен?', 'ask_style': 'Выберите стиль:', 'ask_text_topic': 'О чём должен быть текст? Напишите:', 'ask_image_style': 'Выберите стиль изображения:', 'ask_ratio': 'Выберите формат:', 'ask_image_prompt': 'Опишите, какое изображение нужно:', 'ask_video': 'Какое видео ищем? Напишите (выход: /cancel).', 'need_text': 'Пожалуйста, отправьте текст.', 'bad_input': 'Слишком коротко или слишком длинно. Напишите ещё раз.', 'busy': 'Предыдущий запрос ещё выполняется, подождите.', 'working': '⏳ Готовлю...', 'working_image': '⏳ Рисую, это может занять 1–2 минуты...', 'done': '✅ Готово', 'again': '🔁 Создать ещё', 'no_videos': 'Ничего не найдено. Попробуйте другие слова.', 'video_note': 'Видео принадлежат авторам, ссылки ведут на источник.', 'quota': 'Дневной лимит вашего тарифа исчерпан. Попробуйте завтра или /premium.', 'unavailable': 'Сервис сейчас недоступен. Попробуйте позже. Лимит не списан.', 'not_configured': 'Этот раздел ещё не настроен.', 'not_found': 'Не найдено.', 'deleted': 'Удалено.', 'delete': '🗑 Удалить', 'expired': 'Эта кнопка устарела. Начните заново из меню.', 'image_failed_timeout': 'Изображение создавалось слишком долго. Лимит не списан.', 'image_failed_provider_error': 'Сервис изображений недоступен. Лимит не списан.', 'image_failed_invalid_image': 'Получилось неподходящее изображение. Лимит не списан.', 'image_failed_internal_error': 'Произошла ошибка. Лимит не списан.'},
 'en': {'welcome': 'Hi, {name}! 👋\nStory AI: ideas, texts, images and video links right here in the chat.\n{slogan}', 'menu': 'Pick a section from the menu below 👇', 'history_empty': 'No saved results yet.', 'help': 'Pick a section in the menu and answer the questions.\n/ideas · /text · /image · /video · /history · /settings · /language · /premium · /cancel', 'cancelled': 'Cancelled.', 'ask_category': 'What kind of story ideas?', 'ask_idea_topic': 'Type the topic:', 'skip': 'Skip', 'ask_kind': 'What kind of text?', 'ask_style': 'Choose a style:', 'ask_text_topic': 'What should the text be about?', 'ask_image_style': 'Choose an image style:', 'ask_ratio': 'Choose a format:', 'ask_image_prompt': 'Describe the image you want:', 'ask_video': 'What video are we looking for? (exit: /cancel)', 'need_text': 'Please send text.', 'bad_input': 'Too short or too long. Please retype.', 'busy': 'Your previous request is still running, please wait.', 'working': '⏳ Working on it...', 'working_image': '⏳ Drawing, this may take 1–2 minutes...', 'done': '✅ Done', 'again': '🔁 Create more', 'no_videos': 'Nothing found. Try different words.', 'video_note': 'Videos belong to their owners; links go to the original source.', 'quota': "You've used today's limit for your plan. Try tomorrow or see /premium.", 'unavailable': 'The service is unavailable right now. Try later. Your quota was not used.', 'not_configured': 'This section is not configured yet.', 'not_found': 'Not found.', 'deleted': 'Deleted.', 'delete': '🗑 Delete', 'expired': 'This button has expired. Start again from the menu.', 'image_failed_timeout': 'The image took too long. Your quota was not used.', 'image_failed_provider_error': 'The image service is unavailable. Your quota was not used.', 'image_failed_invalid_image': 'The image was not usable. Your quota was not used.', 'image_failed_internal_error': 'Something went wrong. Your quota was not used.'}}
for _lang, _table in _FLOW_TEXTS.items():
    TEXTS[_lang].update(_table)

MENU = {
    'uz': {'ideas': "💡 G'oyalar", 'text': '✍️ Matn', 'image': '🖼 Rasm', 'video': '🎬 Video', 'history': '🗂 Tarix', 'settings': '⚙️ Sozlamalar'},
    'ru': {'ideas': '💡 Идеи', 'text': '✍️ Текст', 'image': '🖼 Картинка', 'video': '🎬 Видео', 'history': '🗂 История', 'settings': '⚙️ Настройки'},
    'en': {'ideas': '💡 Ideas', 'text': '✍️ Text', 'image': '🖼 Image', 'video': '🎬 Video', 'history': '🗂 History', 'settings': '⚙️ Settings'},
}

CATEGORY_NAMES = {
    'uz': {'personal_life': 'Shaxsiy hayot', 'daily_lifestyle': 'Kundalik hayot', 'motivation': 'Motivatsiya', 'friendship': "Do'stlik", 'birthday': "Tug'ilgan kun", 'love': 'Sevgi', 'travel': 'Sayohat', 'food': 'Taom', 'fashion': 'Moda', 'technology': 'Texnologiya', 'cars': 'Mashinalar', 'business': 'Biznes', 'products': 'Mahsulotlar', 'sales': 'Savdo', 'education': "Ta'lim", 'entertainment': "Ko'ngilochar", 'custom': "O'z mavzum"},
    'ru': {'personal_life': 'Личная жизнь', 'daily_lifestyle': 'Будни', 'motivation': 'Мотивация', 'friendship': 'Дружба', 'birthday': 'День рождения', 'love': 'Любовь', 'travel': 'Путешествия', 'food': 'Еда', 'fashion': 'Мода', 'technology': 'Технологии', 'cars': 'Авто', 'business': 'Бизнес', 'products': 'Товары', 'sales': 'Продажи', 'education': 'Образование', 'entertainment': 'Развлечения', 'custom': 'Своя тема'},
    'en': {'personal_life': 'Personal life', 'daily_lifestyle': 'Daily life', 'motivation': 'Motivation', 'friendship': 'Friendship', 'birthday': 'Birthday', 'love': 'Love', 'travel': 'Travel', 'food': 'Food', 'fashion': 'Fashion', 'technology': 'Technology', 'cars': 'Cars', 'business': 'Business', 'products': 'Products', 'sales': 'Sales', 'education': 'Education', 'entertainment': 'Entertainment', 'custom': 'My own topic'},
}

KIND_NAMES = {
    'uz': {'instagram_story': 'Instagram story', 'telegram_story': 'Telegram story', 'caption': 'Caption', 'post_description': 'Post matni', 'headline': 'Sarlavha', 'quote': 'Iqtibos', 'ad_copy': 'Reklama matni', 'product_description': 'Mahsulot tavsifi', 'call_to_action': 'Harakatga chaqiriq', 'hashtags': 'Hashtaglar'},
    'ru': {'instagram_story': 'Instagram сторис', 'telegram_story': 'Telegram сторис', 'caption': 'Подпись', 'post_description': 'Текст поста', 'headline': 'Заголовок', 'quote': 'Цитата', 'ad_copy': 'Реклама', 'product_description': 'Описание товара', 'call_to_action': 'Призыв', 'hashtags': 'Хештеги'},
    'en': {'instagram_story': 'Instagram story', 'telegram_story': 'Telegram story', 'caption': 'Caption', 'post_description': 'Post text', 'headline': 'Headline', 'quote': 'Quote', 'ad_copy': 'Ad copy', 'product_description': 'Product description', 'call_to_action': 'Call to action', 'hashtags': 'Hashtags'},
}

STYLE_NAMES = {
    'uz': {'professional': 'Professional', 'minimalist': 'Minimal', 'funny': 'Kulgili', 'emotional': 'Hissiyotli', 'motivational': 'Motivatsion', 'luxury': 'Hashamatli', 'friendly': 'Samimiy', 'business': 'Biznes', 'trendy': 'Trend', 'creative': 'Kreativ'},
    'ru': {'professional': 'Профессиональный', 'minimalist': 'Минимализм', 'funny': 'Смешной', 'emotional': 'Эмоциональный', 'motivational': 'Мотивирующий', 'luxury': 'Люкс', 'friendly': 'Дружелюбный', 'business': 'Деловой', 'trendy': 'Трендовый', 'creative': 'Креативный'},
    'en': {'professional': 'Professional', 'minimalist': 'Minimalist', 'funny': 'Funny', 'emotional': 'Emotional', 'motivational': 'Motivational', 'luxury': 'Luxury', 'friendly': 'Friendly', 'business': 'Business', 'trendy': 'Trendy', 'creative': 'Creative'},
}

IMAGE_STYLE_NAMES = {
    'uz': {'minimalist': 'Minimal', 'cinematic': 'Kino', 'luxury': 'Hashamat', 'modern': 'Zamonaviy', 'futuristic': 'Futuristik', 'editorial': 'Jurnal', 'realistic': 'Realistik', '3d': '3D', 'artistic': 'Badiiy'},
    'ru': {'minimalist': 'Минимализм', 'cinematic': 'Кино', 'luxury': 'Люкс', 'modern': 'Модерн', 'futuristic': 'Футуризм', 'editorial': 'Журнал', 'realistic': 'Реализм', '3d': '3D', 'artistic': 'Арт'},
    'en': {'minimalist': 'Minimal', 'cinematic': 'Cinematic', 'luxury': 'Luxury', 'modern': 'Modern', 'futuristic': 'Futuristic', 'editorial': 'Editorial', 'realistic': 'Realistic', '3d': '3D', 'artistic': 'Artistic'},
}

USAGE_NAMES = {
    "uz": {"ideas": "G'oyalar", "text": "Matn", "image": "Rasm", "video_search": "Video qidiruv", "reel": "Reel"},
    "ru": {"ideas": "Идеи", "text": "Тексты", "image": "Картинки", "video_search": "Поиск видео", "reel": "Reel"},
    "en": {"ideas": "Ideas", "text": "Texts", "image": "Images", "video_search": "Video search", "reel": "Reel"},
}


def menu_action(text: str) -> str | None:
    """Map a main-menu button label (any language) to its action."""
    for labels in MENU.values():
        for action, label in labels.items():
            if text == label:
                return action
    return None


def format_idea(number: int, idea: dict, lang: str) -> str:
    lines = [f"{number}. {idea['title']}", "", idea["text"], ""]
    lines += [f"• {step}" for step in idea["structure"]]
    lines += ["", f"🎨 {idea['visual_suggestion']}", f"🖼 {idea['background']}"]
    if idea.get("call_to_action"):
        lines.append(f"👉 {idea['call_to_action']}")
    return "\n".join(lines)


def format_variants(variants: list[str], hashtags: list[str]) -> list[str]:
    tags = "\n\n" + " ".join(hashtags) if hashtags else ""
    return [variant + tags for variant in variants]


def format_videos(results: list[dict], lang: str) -> str:
    blocks = []
    for n, r in enumerate(results, 1):
        seconds = r.get("duration_seconds")
        length = f" · {seconds // 60}:{seconds % 60:02d}" if seconds else ""
        blocks.append(f"{n}. {r['title']}\n{r['channel']} ({r['source']}){length}\n{r['url']}")
    return "\n\n".join(blocks) + "\n\n" + t(lang, "video_note")


def format_usage(snapshot: dict, lang: str = "uz") -> str:
    names = USAGE_NAMES.get(lang, USAGE_NAMES["uz"])
    return "\n".join(f"• {names.get(name, name)}: {f['used']}/{f['limit']}"
                     for name, f in snapshot["features"].items() if f["limit"] > 0 and name != "reel") or "-"
