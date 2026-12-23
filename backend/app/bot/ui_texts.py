"""Texts of the button screens. They override older texts that told people to type commands."""
from __future__ import annotations

# The keyboard has two layers: categories first, then the buttons of the chosen one.
SECTIONS: dict[str, tuple[str, ...]] = {
    "c_data": ("setup", "info", "test", "faq", "quick"),
    "c_reply": ("mode", "pause", "style", "hours"),
    "c_premium": ("premium", "profile", "groups"),
    "c_stats": ("status", "report", "week"),
    "c_help": ("guide", "help", "language", "feedback", "paysupport"),
}
SECTION_OF = {action: section for section, actions in SECTIONS.items() for action in actions}

# action -> label
MENU_LABELS = {
    "test": ("🧪 Botni sinab ko'rish", '🧪 Проверить бота', '🧪 Test the bot'),
    "pause": ("⏸ Botni to'xtatib turish", '⏸ Остановить на время', '⏸ Pause the bot'),
    "week": ('🗓 7 kunlik hisobot', '🗓 Отчёт за 7 дней', '🗓 7-day report'),
    "c_data": ('📚 Bot bilimi', '📚 Что знает бот', '📚 Bot knowledge'),
    "c_reply": ('🤖 Javob sozlamalari', '🤖 Настройка ответов', '🤖 Reply settings'),
    "c_premium": ('💎 Premium xizmatlar', '💎 Премиум-функции', '💎 Premium features'),
    "c_stats": ('📊 Statistika', '📊 Статистика', '📊 Statistics'),
    "c_help": ('⚙️ Til va yordam', '⚙️ Язык и помощь', '⚙️ Language and help'),
    "back": ('⬅️ Bosh menyu', '⬅️ В главное меню', '⬅️ Main menu'),
    "setup": ('🧭 Savollar orqali kiritish', '🧭 Заполнить по вопросам', '🧭 Fill in by questions'),
    "info": ("📝 Ma'lumot yozish", '📝 Написать информацию', '📝 Write information'),
    "mode": ('📨 Javob berish usuli', '📨 Как отвечать', '📨 How to reply'),
    "status": ('✅ Bot holati', '✅ Состояние бота', '✅ Bot status'),
    "report": ('📈 Bugungi hisobot', '📈 Отчёт за сегодня', "📈 Today's report"),
    "premium": ('⭐ Premium sotib olish', '⭐ Купить Премиум', '⭐ Buy Premium'),
    "faq": ('❔ Narx va manzil javobi', '❔ Ответ о цене и адресе', '❔ Price and address'),
    "quick": ("⚡ So'zga tayyor javob", '⚡ Ответ на слово', '⚡ Keyword replies'),
    "hours": ('⏰ Ish vaqtini belgilash', '⏰ Задать часы работы', '⏰ Set work hours'),
    "style": ('🎨 Gapirish uslubi', '🎨 Стиль общения', '🎨 Tone of voice'),
    "profile": ("👤 Profilni o'zgartirish", '👤 Изменить профиль', '👤 Edit my profile'),
    "groups": ('👥 Guruhda javob berish', '👥 Ответы в группах', '👥 Group replies'),
    "guide": ("📖 Qo'llanma", '📖 Инструкция', '📖 Guide'),
    "feedback": ('💬 Taklif va shikoyat', '💬 Идея или жалоба', '💬 Ideas and complaints'),
    "language": ('🌐 Tilni almashtirish', '🌐 Сменить язык', '🌐 Change language'),
    "paysupport": ("💳 To'lov muammosi", '💳 Проблема с оплатой', '💳 Payment problem'),
    "help": ('❓ Qisqa yordam', '❓ Краткая помощь', '❓ Quick help'),
}
# labels of earlier keyboards: a keyboard already on someone's phone keeps working
PREVIOUS_LABELS = {"🧪 Sinab ko'rish": 'test', '🧪 Проверить': 'test', '🧪 Try it': 'test', '⏸ Pauza': 'pause', '⏸ Пауза': 'pause', '⏸ Pause': 'pause', '🗓 Haftalik': 'week', '🗓 За неделю': 'week', '🗓 Weekly': 'week', '📚 Bilimlar': 'c_data', '📚 База знаний': 'c_data', '📚 Knowledge': 'c_data', '🤖 Javob berish': 'c_reply', '🤖 Ответы': 'c_reply', '🤖 Replies': 'c_reply', '💎 Imkoniyatlar': 'c_premium', '💎 Возможности': 'c_premium', '💎 Extras': 'c_premium', '📊 Natijalar': 'c_stats', '📊 Результаты': 'c_stats', '📊 Results': 'c_stats', '⚙️ Sozlama va yordam': 'c_help', '⚙️ Настройки и помощь': 'c_help', '⚙️ Settings and help': 'c_help', '⬅️ Asosiy menyu': 'back', '⬅️ Главное меню': 'back', "🧭 Ma'lumot ustasi": 'setup', '🧭 Мастер данных': 'setup', '🧭 Setup wizard': 'setup', "📝 Ma'lumotlar": 'info', '📝 Информация': 'info', '📝 Information': 'info', '⚙️ Rejim': 'mode', '⚙️ Режим': 'mode', '⚙️ Mode': 'mode', '📊 Holat': 'status', '📊 Статус': 'status', '📊 Status': 'status', '📈 Hisobot': 'report', '📈 Отчёт': 'report', '📈 Report': 'report', '⭐ Premium': 'premium', '⭐ Премиум': 'premium', '❔ Tayyor savollar': 'faq', '❔ Частые вопросы': 'faq', '❔ FAQ': 'faq', '⚡ Tayyor javoblar': 'quick', '⚡ Быстрые ответы': 'quick', '⚡ Quick replies': 'quick', '⏰ Ish vaqti': 'hours', '⏰ Рабочие часы': 'hours', '⏰ Work hours': 'hours', '🎨 Uslub': 'style', '🎨 Стиль': 'style', '🎨 Style': 'style', '👤 Profil': 'profile', '👤 Профиль': 'profile', '👤 Profile': 'profile', '👥 Guruhlar': 'groups', '👥 Группы': 'groups', '👥 Groups': 'groups', '💬 Fikr bildirish': 'feedback', '💬 Отзыв': 'feedback', '💬 Feedback': 'feedback', '🌐 Til': 'language', '🌐 Язык': 'language', '🌐 Language': 'language', "💳 To'lov yordami": 'paysupport', '💳 Вопрос по оплате': 'paysupport', '💳 Payment help': 'paysupport', '❓ Yordam': 'help', '❓ Помощь': 'help', '❓ Help': 'help'}
ADMIN_LABEL = {"uz": "🛠 Admin panel", "ru": "🛠 Админ-панель", "en": "🛠 Admin panel"}

# key -> (uz, ru, en)
ROWS = {
    'ask_test': ("Mijoz kabi savol yozing. Javobni faqat siz ko'rasiz (1 ta limit sarflanadi).", 'Напишите вопрос как клиент. Ответ увидите только вы (расходует 1 из лимита).', 'Ask as a customer would. Only you see the answer (uses 1 of your limit).'),
    'test_reply': ('🧪 Bot shunday javob beradi:\n\n{reply}', '🧪 Бот ответит так:\n\n{reply}', '🧪 The bot would answer:\n\n{reply}'),
    'test_unknown': ("🧪 Bot bu savolga javob bilmaydi va uni sizga yuboradi. 📝 Ma'lumot yozishga qo'shing.", '🧪 Бот не знает ответа и передаст вопрос вам. Дополните «📝 Написать информацию».', '🧪 The bot does not know this and would forward it to you. Add it to 📝 Write information.'),
    'test_no_info': ("Avval 📝 Ma'lumot yozishni kiriting.", 'Сначала заполните «📝 Написать информацию».', 'Fill in 📝 Write information first.'),
    'b_try_again': ('🔁 Yana savol', '🔁 Ещё вопрос', '🔁 Another question'),
    'pause_off': ("▶️ Bot ishlayapti. Qancha vaqtga to'xtatay?", '▶️ Бот работает. На сколько остановить?', '▶️ The bot is active. Pause for how long?'),
    'pause_on': ('⏸ Bot {until} gacha javob bermaydi.', '⏸ Бот молчит до {until}.', '⏸ The bot is paused until {until}.'),
    'b_1h': ('1 soat', '1 час', '1 hour'),
    'b_3h': ('3 soat', '3 часа', '3 hours'),
    'b_today': ('Bugun oxirigacha', 'До конца дня', 'Rest of today'),
    'b_resume': ('▶️ Davom ettirish', '▶️ Продолжить', '▶️ Resume'),
    'week': ('🗓 Oxirgi 7 kundagi javoblar:\n\n{rows}\n\nJami: {total}', '🗓 Ответы за 7 дней:\n\n{rows}\n\nВсего: {total}', '🗓 Replies in the last 7 days:\n\n{rows}\n\nTotal: {total}'),
    'b_clear_info': ("🗑 Ma'lumotni o'chirish", '🗑 Удалить информацию', '🗑 Delete information'),
    'confirm_clear': ("Ma'lumot butunlay o'chirilsinmi?", 'Удалить информацию полностью?', 'Delete all your information?'),
    'b_yes_delete': ("Ha, o'chirilsin", 'Да, удалить', 'Yes, delete'),
    'cleared': ("🗑 Ma'lumot o'chirildi.", '🗑 Информация удалена.', '🗑 Information deleted.'),
    'b_broadcast': ('📣 Hammaga xabar yuborish', '📣 Написать всем', '📣 Message everyone'),
    'b_premium_list': ('⭐ Buy Premiumlar', '⭐ Купить Премиум-список', '⭐ Buy Premium users'),
    'b_banned_list': ('🚫 Bloklanganlar', '🚫 Заблокированные', '🚫 Banned'),
    'b_message': ('✉️ Xabar yozish', '✉️ Написать', '✉️ Message'),
    'b_send_all': ('✅ Yuborish', '✅ Отправить', '✅ Send'),
    'ask_broadcast': ('Hammaga yuboriladigan matnni yozing ({limit} belgigacha):', 'Напишите текст рассылки (до {limit} символов):', 'Write the broadcast text (up to {limit} characters):'),
    'confirm_broadcast': ('{count} kishiga yuborilsinmi?\n\n{body}', 'Отправить {count} людям?\n\n{body}', 'Send to {count} people?\n\n{body}'),
    'ask_message': ('{id} ga yuboriladigan xabarni yozing:', 'Напишите сообщение для {id}:', 'Write the message for {id}:'),
    'sent_count': ('✅ Yuborildi: {sent}/{total}', '✅ Отправлено: {sent}/{total}', '✅ Sent: {sent}/{total}'),
    'from_admin': ('✉️ Administratordan:\n\n{body}', '✉️ От администратора:\n\n{body}', '✉️ From the administrator:\n\n{body}'),
    'list_premium': ('⭐ Buy Premium foydalanuvchilar: {count}', '⭐ Купить Премиум-пользователи: {count}', '⭐ Buy Premium users: {count}'),
    'list_banned': ('🚫 Bloklanganlar: {count}', '🚫 Заблокированные: {count}', '🚫 Banned: {count}'),
    'sec_c_data': ('📚 Bot bilimi: bot nimani bilishini shu yerda kiritasiz.', '📚 Что знает бот: что должен знать бот.', '📚 Bot knowledge: what the bot should know.'),
    'sec_c_reply': ('🤖 Javob sozlamalari: rejim, uslub va vaqt.', '🤖 Настройка ответов: режим, стиль и часы.', '🤖 Reply settings: mode, style and hours.'),
    'sec_c_premium': ('💎 Premium xizmatlar: Premium, profil va guruhlar.', '💎 Премиум-функции: Премиум, профиль и группы.', '💎 Premium features: Premium, profile and groups.'),
    'sec_c_stats': ('📊 Statistika: holat va hisobot.', '📊 Статистика: статус и отчёт.', '📊 Statistics: status and report.'),
    'sec_c_help': ('⚙️ Til va yordam.', '⚙️ Язык и помощь.', '⚙️ Language and help.'),
    'sec_back': ("🏠 Asosiy menyu. Bo'limni tanlang:", '🏠 Главное меню. Выберите раздел:', '🏠 Main menu. Choose a section:'),
    'help': ("Pastdagi bo'limni tanlang, keyin kerakli tugmani bosing. Hammasi 📖 Qo'llanma tugmasida tushuntirilgan.", 'Выберите раздел внизу, затем нужную кнопку. Всё объяснено по кнопке 📖 Инструкция.', 'Pick a section below, then a button. Everything is explained under 📖 Guide.'),
    'tools': ('🧰 Barcha qulayliklar pastdagi tugmalarda 👇', '🧰 Все функции на кнопках внизу 👇', '🧰 Everything is on the buttons below 👇'),
    'premium_only': ('Bu qulaylik faqat Premiumda.', 'Эта функция только в Premium.', 'This feature is Premium only.'),
    'quota': ('Bugungi javob limiti tugadi. ⭐ Buy Premium sotib olish tugmasini bosing.', 'Дневной лимит ответов исчерпан. Нажмите ⭐ Купить Премиум.', "Today's reply limit is used up. Press ⭐ Buy Premium."),
    'setup_done': ("✅ Ma'lumot saqlandi. Tahrirlash: 📝 Ma'lumot yozish.", '✅ Данные сохранены. Изменить: 📝 Написать информацию.', '✅ Saved. Edit with 📝 Write information.'),
    'guide': ("📖 Qo'llanma\n\nBOSHLASH\n1. Telegram sozlamalarida «Chatni avtomatlashtirish» (yoki Telegram Business → Chatbotlar) bo'limiga bot username'ini qo'shing va javob yozishga ruxsat bering.\n2. Bot bilimini to'ldiring.\n3. Sinab ko'ring va javob berish usulini tanlang.\n\n📚 BOT BILIMI\n🧭 Savollar orqali kiritish: 6 ta savolga javob berasiz\n📝 Ma'lumot yozish: hammasini bitta xabarda yozasiz yoki o'chirasiz\n🧪 Botni sinab ko'rish: javobni faqat siz ko'rasiz\n❔ Narx va manzil javobi: tayyor mavzular (Premium)\n⚡ So'zga tayyor javob: o'zingiz tanlagan so'zga javob (Premium)\n\n🤖 JAVOB SOZLAMALARI\n📨 Javob berish usuli: avval siz tasdiqlaysiz, o'zi yuboradi yoki jim turadi\n⏸ Botni to'xtatib turish: 1 soat, 3 soat yoki kun oxirigacha\n🎨 Gapirish uslubi: rasmiy, do'stona yoki qisqa (Premium)\n⏰ Ish vaqtini belgilash: qaysi soatlarda javob berishi (Premium)\n\n💎 PREMIUM XIZMATLAR\n⭐ Premium sotib olish: Telegram Stars bilan\n👤 Profilni o'zgartirish: ism, bio, rasm, bio'ning o'zi almashishi\n👥 Guruhda javob berish: guruhlar va kanal izohlari\n\n📊 STATISTIKA\n✅ Bot holati: ulanganmi, tarif va qolgan limit\n📈 Bugungi hisobot: javoblar va javobsiz savollar (Premium, 21:00 da o'zi keladi)\n🗓 7 kunlik hisobot: kunma-kun javoblar soni\n\n⚙️ TIL VA YORDAM\n📖 Qo'llanma: shu matn\n❓ Qisqa yordam: eng qisqa tushuntirish\n🌐 Tilni almashtirish: o'zbek, rus, ingliz\n💬 Taklif va shikoyat: fikringiz administratorga boradi\n💳 To'lov muammosi: to'lov bo'yicha aloqa\n\nBILIB QO'YING\n• Bot bilmagan savolni sizga yuboradi.\n• O'zingiz yozsangiz, bot o'sha chatda 10 daqiqa jim turadi.\n• Guruhda «har bir xabar» rejimi uchun botni admin qiling.\n• Profil uchun Telegram'da profilni tahrirlash ruxsatini bering.", '📖 Инструкция\n\nНАЧАЛО\n1. В настройках Telegram откройте «Автоматизацию чатов» (или Telegram для бизнеса → Чат-боты), добавьте бота и разрешите отвечать.\n2. Заполните информацию.\n3. Проверьте бота и выберите, как отвечать.\n\n📚 ЧТО ЗНАЕТ БОТ\n🧭 Заполнить по вопросам: ответьте на 6 вопросов\n📝 Написать информацию: одним сообщением, там же удаление\n🧪 Проверить бота: ответ видите только вы\n❔ Ответ о цене и адресе: готовые темы (Premium)\n⚡ Ответ на слово: ответ на ваше слово (Premium)\n\n🤖 НАСТРОЙКА ОТВЕТОВ\n📨 Как отвечать: с подтверждением, сам или молчит\n⏸ Остановить на время: 1 час, 3 часа или до конца дня\n🎨 Стиль общения: деловой, дружеский, краткий (Premium)\n⏰ Задать часы работы: когда отвечать (Premium)\n\n💎 ПРЕМИУМ-ФУНКЦИИ\n⭐ Купить Премиум: за Telegram Stars\n👤 Изменить профиль: имя, bio, фото, авто-bio\n👥 Ответы в группах: группы и комментарии канала\n\n📊 СТАТИСТИКА\n✅ Состояние бота: подключение, тариф, лимит\n📈 Отчёт за сегодня: ответы и вопросы без ответа (Premium, приходит в 21:00)\n🗓 Отчёт за 7 дней: ответы по дням\n\n⚙️ ЯЗЫК И ПОМОЩЬ\n📖 Инструкция: этот текст\n❓ Краткая помощь: самое краткое объяснение\n🌐 Сменить язык: узбекский, русский, английский\n💬 Идея или жалоба: сообщение дойдёт администратору\n💳 Проблема с оплатой: связь по оплате\n\nПОЛЕЗНО\n• Если бот не знает ответа, передаст вопрос вам.\n• Если вы ответили сами, бот молчит в этом чате 10 минут.\n• Для режима «каждое сообщение» сделайте бота админом группы.\n• Для профиля разрешите боту его редактировать.', "📖 Guide\n\nSTART\n1. In Telegram settings open Chat automation (or Telegram Business → Chatbots), add the bot and allow it to reply.\n2. Fill in the information.\n3. Test the bot and choose how it replies.\n\n📚 BOT KNOWLEDGE\n🧭 Fill in by questions: answer 6 questions\n📝 Write information: one message; delete it there too\n🧪 Test the bot: only you see the answer\n❔ Price and address: ready topics (Premium)\n⚡ Keyword replies: your own keyword (Premium)\n\n🤖 REPLY SETTINGS\n📨 How to reply: approve first, automatic or off\n⏸ Pause the bot: 1 hour, 3 hours or the rest of the day\n🎨 Tone of voice: formal, friendly or short (Premium)\n⏰ Set work hours: when to reply (Premium)\n\n💎 PREMIUM FEATURES\n⭐ Buy Premium: with Telegram Stars\n👤 Edit my profile: name, bio, photo, auto bio\n👥 Group replies: groups and channel comments\n\n📊 STATISTICS\n✅ Bot status: connection, plan, limit\n📈 Today's report: replies and unanswered questions (Premium, sent at 21:00)\n🗓 7-day report: replies per day\n\n⚙️ LANGUAGE AND HELP\n📖 Guide: this text\n❓ Quick help: the shortest explanation\n🌐 Change language: Uzbek, Russian, English\n💬 Ideas and complaints: goes to the administrator\n💳 Payment problem: payment contact\n\nGOOD TO KNOW\n• Unknown questions are forwarded to you.\n• If you reply yourself, the bot is quiet in that chat for 10 minutes.\n• For 'every message' make the bot a group admin.\n• For profile changes allow the bot to edit your profile."),
    'faq_full': ("Tayyor javoblar limiti to'lgan ({limit}). ⚡ So'zga tayyor javob bo'limida ortiqchasini o'chiring.", 'Лимит ответов заполнен ({limit}). Удалите лишние в ⚡ Ответ на слово.', 'The limit is full ({limit}). Delete some in ⚡ Keyword replies.'),
    'name_usage': ('Ism va familiyani shunday yozing: Ali | Valiyev', 'Напишите имя и фамилию так: Али | Валиев', 'Write the name like this: Ali | Valiyev'),
    'bio_usage': ('Bio {limit} belgidan oshmasin.', 'Bio не длиннее {limit} символов.', 'The bio must be at most {limit} characters.'),
    'biotime_usage': ('Matn {limit} belgidan oshmasin.', 'Текст не длиннее {limit} символов.', 'The text must be at most {limit} characters.'),
    'biotime_needs': ('Saqlandi. Ishlashi uchun ⏰ Ish vaqtini belgilash ni kiriting va botga bio ruxsatini bering.', 'Сохранено. Задайте ⏰ Задать часы работы и разрешите боту менять bio.', 'Saved. Set ⏰ Set work hours and allow the bot to edit your bio.'),
    'hours_usage': ('Ish vaqtini shunday yozing: 09:00-18:00', 'Напишите часы так: 09:00-18:00', 'Write the hours like this: 09:00-18:00'),
    'hours_panel': ('⏰ Hozirgi ish vaqti: {current}\nTanlang:', '⏰ Сейчас: {current}\nВыберите:', '⏰ Current: {current}\nChoose:'),
    'ask_name': ('Yangi ism va familiyani yozing: Ali | Valiyev', 'Напишите имя и фамилию: Али | Валиев', 'Send the new name: Ali | Valiyev'),
    'ask_bio': ('Matnni yozing ({limit} belgigacha):', 'Напишите текст (до {limit} символов):', 'Send the text (up to {limit} characters):'),
    'ask_key': ("Mijoz yozadigan kalit so'zni yuboring, masalan: narx ({limit} belgigacha)", 'Отправьте ключевое слово, например: цена (до {limit} символов)', 'Send the keyword, for example: price (up to {limit} characters)'),
    'ask_answer': ("Endi shu so'zga javobni yozing:", 'Теперь напишите ответ:', 'Now write the answer:'),
    'quick_panel': ("⚡ So'zga tayyor javob (o'chirish uchun bosing):\n\n{items}", '⚡ Ответ на слово (нажмите, чтобы удалить):\n\n{items}', '⚡ Keyword replies (press to delete):\n\n{items}'),
    'profile_panel': ("👤 Profilni o'zgartirishni boshqarish:", '👤 Управление профилем:', '👤 Edit my profile:'),
    'biotime_panel': ('🕒 Bio jadvali\nIsh vaqtida: {work}\nIshdan keyin: {off}', '🕒 Расписание bio\nВ рабочее время: {work}\nПосле работы: {off}', '🕒 Bio schedule\nAt work: {work}\nAfter work: {off}'),
    'cancelled': ('Bekor qilindi.', 'Отменено.', 'Cancelled.'),
    'groups_panel': ("👥 Guruhda javob berish. Botni guruhga qo'shing. Guruh tugmasini bosib rejimni almashtiring.\nGuruhda javoblar tasdiqlashsiz yuboriladi va ma'lumotingizni a'zolar ko'radi.\n\n«Har bir xabar» ishlashi uchun botni guruhda admin qiling. Kanal izohlari uchun botni kanalning muhokama guruhiga qo'shing.", '👥 Ответы в группах. Добавьте бота в группу. Нажмите на группу, чтобы сменить режим.\nВ группах ответы уходят без подтверждения, участники видят вашу информацию.\n\nДля «Каждое сообщение» сделайте бота админом. Для комментариев канала добавьте бота в группу обсуждения.', "👥 Group replies. Add the bot to a group. Press a group to change its mode.\nGroup replies are sent without approval and members see your information.\n\nFor 'Every message' make the bot an admin. For channel comments add it to the channel's discussion group."),
    'group_added': ('✅ Guruh ulandi: {title}', '✅ Группа подключена: {title}', '✅ Group connected: {title}'),
    'group_taken': ('Bu guruh boshqa foydalanuvchiga ulangan.', 'Эта группа подключена другим пользователем.', 'This group is connected by someone else.'),
    'channel_hint': ("Kanal postlariga bot yozmaydi. Izohlarga javob berishi uchun botni kanalning muhokama guruhiga qo'shing.", 'В постах канала бот не пишет. Добавьте его в группу обсуждения.', "The bot does not write in channels. Add it to the channel's discussion group."),
    'gm_mention': ('murojaat qilinganda', 'по обращению', 'when addressed'),
    'gm_all': ('har bir xabar', 'каждое сообщение', 'every message'),
    'gm_off': ("o'chiq", 'выключено', 'off'),
    'admin_panel': ('🛠 Admin panel', '🛠 Админ-панель', '🛠 Admin panel'),
    'ask_id': ('Foydalanuvchining Telegram ID raqamini yuboring:', 'Отправьте Telegram ID:', 'Send the Telegram ID:'),
    'pick_user': ('Foydalanuvchini tanlang (oxirgi 20 ta):', 'Выберите пользователя (последние 20):', 'Pick a user (latest 20):'),
    'user_missing': ('Foydalanuvchi topilmadi.', 'Пользователь не найден.', 'User not found.'),
    'user_card': ('👤 {name}\nID: {id}\nTarif: {plan}\nMuddati: {until}\nBloklangan: {banned}', '👤 {name}\nID: {id}\nТариф: {plan}\nДо: {until}\nЗаблокирован: {banned}', '👤 {name}\nID: {id}\nPlan: {plan}\nUntil: {until}\nBanned: {banned}'),
    'b_cancel': ('✖️ Bekor qilish', '✖️ Отмена', '✖️ Cancel'),
    'b_back': ('« Orqaga', '« Назад', '« Back'),
    'b_skip': ("⏭ O'tkazib yuborish", '⏭ Пропустить', '⏭ Skip'),
    'b_name': ("✏️ Ismni o'zgartirish", '✏️ Изменить имя', '✏️ Change name'),
    'b_bio': ('📄 Bio yozish', '📄 Написать bio', '📄 Write bio'),
    'b_photo': ("🖼 Profil rasmini qo'yish", '🖼 Поставить фото', '🖼 Set photo'),
    'b_biotime': ("🕒 Bio o'zi almashsin", '🕒 Авто-смена bio', '🕒 Auto-change bio'),
    'b_clear': ("🗑 Bioni o'chirish", '🗑 Очистить bio', '🗑 Clear bio'),
    'b_bio_work': ('💼 Ish vaqtidagi bio', '💼 Bio в работе', '💼 Bio at work'),
    'b_bio_off': ('🌙 Ishdan keyingi bio', '🌙 Bio после работы', '🌙 Bio after work'),
    'b_hours': ('⏰ Ish vaqtini belgilash', '⏰ Часы', '⏰ Hours'),
    'b_stop': ("⛔ O'chirib qo'yish", '⛔ Выключить', '⛔ Turn off'),
    'b_custom': ('✏️ Boshqa vaqt yozish', '✏️ Другое время', '✏️ Other hours'),
    'b_add': ("➕ Yangi javob qo'shish", '➕ Добавить ответ', '➕ Add a reply'),
    'b_add_group': ("➕ Botni guruhga qo'shish", '➕ Добавить бота в группу', '➕ Add the bot to a group'),
    'b_stats': ('📊 Umumiy statistika', '📊 Общая статистика', '📊 Overall statistics'),
    'b_users': ('👥 Oxirgi foydalanuvchilar', '👥 Последние пользователи', '👥 Latest users'),
    'b_feedbacks': ('💬 Kelgan fikrlar', '💬 Входящие отзывы', '💬 Incoming feedback'),
    'b_payments': ("💳 To'lovlar tarixi", '💳 История платежей', '💳 Payment history'),
    'b_find': ('🔎 ID orqali topish', '🔎 Найти по ID', '🔎 Find by ID'),
    'b_grant30': ('⭐ +30 kun', '⭐ +30 дней', '⭐ +30 days'),
    'b_grant90': ('⭐ +90 kun', '⭐ +90 дней', '⭐ +90 days'),
    'b_revoke': ('❌ Premiumni bekor qilish', '❌ Снять Премиум', '❌ Remove Premium'),
    'b_ban': ('🚫 Bloklash', '🚫 Блокировать', '🚫 Ban'),
    'b_unban': ('✅ Blokdan chiqarish', '✅ Разблокировать', '✅ Unban'),
    'drop': ('❌ Yubormaslik', '❌ Не отправлять', "❌ Don't send"),
    'mode_auto': ("Bot o'zi javob bersin", 'Бот отвечает сам', 'Bot replies by itself'),
    'mode_off': ('Javob bermasin', 'Не отвечать', "Don't reply"),
}

# sentences that read a button's name: written whole so the grammar stays right
ROWS.update({
    "test_unknown": ("🧪 Bot bu savolga javob bilmaydi va uni sizga yuboradi. Javobni «📝 Ma'lumot yozish» tugmasi orqali qo'shing.",
                     "🧪 Бот не знает ответа и передаст вопрос вам. Добавьте ответ кнопкой «📝 Написать информацию».",
                     "🧪 The bot does not know this and would forward it to you. Add it with «📝 Write information»."),
    "test_no_info": ("Avval «📝 Ma'lumot yozish» tugmasi orqali ma'lumot kiriting.",
                     "Сначала заполните информацию кнопкой «📝 Написать информацию».",
                     "Add your information with «📝 Write information» first."),
    "biotime_needs": ("Saqlandi. Ishlashi uchun «⏰ Ish vaqtini belgilash» tugmasini bosing va botga bio ruxsatini bering.",
                      "Сохранено. Нажмите «⏰ Задать часы работы» и разрешите боту менять bio.",
                      "Saved. Press «⏰ Set work hours» and allow the bot to edit your bio."),
})

MENU_LABELS["invite"] = ("🎁 Do'stni taklif qilish", "🎁 Пригласить друга", "🎁 Invite a friend")
SECTIONS["c_premium"] = ("premium", "profile", "groups", "invite")
SECTION_OF["invite"] = "c_premium"
MENU_LABELS["premium"] = ("⭐ Tariflar", "⭐ Тарифы", "⭐ Plans")
PREVIOUS_LABELS.update({"⭐ Premium sotib olish": "premium", "⭐ Купить Премиум": "premium", "⭐ Buy Premium": "premium"})

ROWS.update({
    "premium_only": ("Bu qulaylik yuqoriroq tarifda. Tanlang:", "Эта функция доступна на платном тарифе. Выберите:", "This feature needs a paid plan. Choose:"),
    "quota": ("Bugungi javob limiti tugadi. «⭐ Tariflar» tugmasini bosing.", "Дневной лимит ответов исчерпан. Нажмите «⭐ Тарифы».", "Today's reply limit is used up. Press «⭐ Plans»."),
    "plans": (
        "⭐ Tariflar (30 kun). Hozirgi: {current}\n\n🟢 Start — {start} ⭐\n• kuniga 150 javob, 4000 belgi ma'lumot\n• tayyor javoblar, ish vaqti, uslub, kunlik hisobot\n\n🔵 Pro — {plus} ⭐\n• kuniga 500 javob, 8000 belgi\n• Start + profil (ism, bio, rasm, avto-bio)\n\n🟣 Business — {business} ⭐\n• kuniga 2000 javob, 16000 belgi\n• Pro + guruhlar va kanal izohlari\n\nBepul: kuniga 30 javob, 1500 belgi.",
        "⭐ Тарифы (30 дней). Сейчас: {current}\n\n🟢 Start — {start} ⭐\n• 150 ответов в день, 4000 символов\n• быстрые ответы, часы, стиль, отчёт\n\n🔵 Pro — {plus} ⭐\n• 500 ответов, 8000 символов\n• Start + профиль (имя, bio, фото, авто-bio)\n\n🟣 Business — {business} ⭐\n• 2000 ответов, 16000 символов\n• Pro + группы и комментарии канала\n\nБесплатно: 30 ответов, 1500 символов.",
        "⭐ Plans (30 days). Current: {current}\n\n🟢 Start — {start} ⭐\n• 150 replies a day, 4000 characters\n• keyword replies, work hours, tone, daily report\n\n🔵 Pro — {plus} ⭐\n• 500 replies, 8000 characters\n• Start + profile (name, bio, photo, auto bio)\n\n🟣 Business — {business} ⭐\n• 2000 replies, 16000 characters\n• Pro + groups and channel comments\n\nFree: 30 replies, 1500 characters."),
    "buy_plan": ("{name} — {stars} ⭐", "{name} — {stars} ⭐", "{name} — {stars} ⭐"),
    "b_trial": ("🎁 {days} kun bepul sinash (Pro)", "🎁 {days} дня бесплатно (Pro)", "🎁 {days} days free (Pro)"),
    "b_promo": ("🎟 Promokodim bor", "🎟 У меня промокод", "🎟 I have a promo code"),
    "ask_promo": ("Promokodni yozing:", "Введите промокод:", "Enter the promo code:"),
    "promo_bad": ("Promokod noto'g'ri yoki ishlatib bo'lingan.", "Промокод неверный или уже использован.", "The code is wrong or used up."),
    "higher_active": ("Sizda bundan yuqori tarif amal qilyapti.", "У вас действует тариф выше.", "A higher plan is already active."),
    "plan_on": ("🎉 {name} tarifi {days} kunga yoqildi.", "🎉 Тариф {name} включён на {days} дн.", "🎉 {name} is on for {days} days."),
    "invite": ("🎁 Do'stingiz shu havola orqali kirib tarif sotib olsa, sizga {days} kun qo'shiladi.\n\n{link}\n\nTaklif qilganlaringiz: {friends}", "🎁 Если друг придёт по ссылке и купит тариф, вы получите {days} дней.\n\n{link}\n\nПриглашено: {friends}", "🎁 When a friend joins by this link and buys a plan, you get {days} days.\n\n{link}\n\nInvited: {friends}"),
    "referral_reward": ("🎁 Taklif qilgan do'stingiz tarif oldi. Sizga {days} kun qo'shildi.", "🎁 Ваш друг купил тариф. Вам добавлено {days} дней.", "🎁 Your friend bought a plan. {days} days added."),
    "expiring": ("⏳ Tarifingiz {date} kuni tugaydi. Uzaytirish:", "⏳ Тариф закончится {date}. Продлить:", "⏳ Your plan ends on {date}. Renew:"),
    "b_append": ("➕ Qo'shib yozish", "➕ Дописать", "➕ Add more"),
    "ask_append": ("Qo'shimcha ma'lumotni yozing. Uzun matnni bo'lib-bo'lib qo'shishingiz mumkin.", "Напишите дополнение. Длинный текст можно добавлять частями.", "Send the extra text. Long text can be added in parts."),
    "b_revenue": ("💰 Daromad", "💰 Доход", "💰 Revenue"), "b_prices": ("🏷 Narxlarni o'zgartirish", "🏷 Изменить цены", "🏷 Change prices"),
    "b_promos": ("🎟 Promokod yaratish", "🎟 Создать промокод", "🎟 Create promo code"), "b_ads": ("📢 Reklama havolalari", "📢 Рекламные ссылки", "📢 Ad links"),
    "b_export": ("📤 Ro'yxatni yuklab olish", "📤 Скачать список", "📤 Download the list"), "b_new_ad": ("➕ Yangi havola", "➕ Новая ссылка", "➕ New link"),
    "revenue": ("💰 Daromad (Stars, to'lovlar soni):\n\n{rows}", "💰 Доход (Stars, платежей):\n\n{rows}", "💰 Revenue (Stars, payments):\n\n{rows}"),
    "export_done": ("📤 Foydalanuvchilar ro'yxati. Unda shaxsiy ma'lumot bor, ehtiyot saqlang.", "📤 Список пользователей. В нём личные данные, храните осторожно.", "📤 User list. It holds personal data, keep it safe."),
    "prices": ("🏷 Qaysi tarif narxi o'zgaradi?", "🏷 Цену какого тарифа изменить?", "🏷 Which price to change?"),
    "ask_price": ("{name} uchun yangi narxni yozing (1-10000 Stars):", "Новая цена для {name} (1-10000 Stars):", "New price for {name} (1-10000 Stars):"),
    "promo_admin": ("🎟 Promokodlar:\n{items}\n\nYangisi uchun tarifni tanlang:", "🎟 Промокоды:\n{items}\n\nДля нового выберите тариф:", "🎟 Promo codes:\n{items}\n\nPick a plan for a new one:"),
    "promo_days": ("Necha kunlik?", "На сколько дней?", "How many days?"), "promo_uses": ("Necha kishi ishlata oladi?", "Сколько человек?", "How many people?"),
    "promo_made": ("✅ Promokod: {code}\n{name}, {days} kun, {uses} kishi", "✅ Промокод: {code}\n{name}, {days} дн., {uses} чел.", "✅ Code: {code}\n{name}, {days} days, {uses} people"),
    "ads": ("📢 Har bir reklama joyiga alohida havola bering va natijani solishtiring.\n\n{items}", "📢 Для каждой площадки своя ссылка, сравнивайте результат.\n\n{items}", "📢 Use one link per advertising place and compare.\n\n{items}"),
    "ad_row": ("• {name}: {joined} kirdi, {connected} uladi, {bought} sotib oldi\n{link}", "• {name}: {joined} пришли, {connected} подключили, {bought} купили\n{link}", "• {name}: {joined} joined, {connected} connected, {bought} bought\n{link}"),
    "ask_ad": ("Havola nomini yozing (lotin harflari, raqam, _ ; masalan: kanal1):", "Название ссылки (латиница, цифры, _ ; например: kanal1):", "Link name (latin letters, digits, _ ; e.g. channel1):"),
    "ad_made": ("✅ Havola tayyor:\n{link}", "✅ Ссылка готова:\n{link}", "✅ Your link:\n{link}"),
})

_GUIDE_EDITS = {
    0: {"(Premium, 21:00": "(Start, 21:00", "(Premium)": "(Start)", "ism, bio, rasm, bio'ning o'zi almashishi": "ism, bio, rasm, avto-bio (Pro)",
        "guruhlar va kanal izohlari": "guruhlar va kanal izohlari (Business)", "Telegram Stars bilan": "Start, Pro, Business; bepul sinov va promokod"},
    1: {"(Premium, приходит": "(Start, приходит", "(Premium)": "(Start)", "имя, bio, фото, авто-bio": "имя, bio, фото, авто-bio (Pro)",
        "группы и комментарии канала": "группы и комментарии канала (Business)", "за Telegram Stars": "Start, Pro, Business; пробный период и промокод"},
    2: {"(Premium, sent": "(Start, sent", "(Premium)": "(Start)", "name, bio, photo, auto bio": "name, bio, photo, auto bio (Pro)",
        "groups and channel comments": "groups and channel comments (Business)", "with Telegram Stars": "Start, Pro, Business; free trial and promo codes"},
}
_guides = []
for _i, _text in enumerate(ROWS["guide"]):
    for _old, _new in _GUIDE_EDITS[_i].items():
        _text = _text.replace(_old, _new)
    _text = _text.replace(("⭐ Premium sotib olish", "⭐ Купить Премиум", "⭐ Buy Premium")[_i], MENU_LABELS["premium"][_i])
    _friend = MENU_LABELS["invite"][_i] + (": do'stingiz tarif olsa, kun qo'shiladi", ": бонусные дни за друга", ": bonus days for a friend")[_i]
    _stats = ("📊 STATISTIKA", "📊 СТАТИСТИКА", "📊 STATISTICS")[_i]
    _guides.append(_text.replace("\n\n" + _stats, "\n" + _friend + "\n\n" + _stats))
ROWS["guide"] = tuple(_guides)
