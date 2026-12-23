"""The detailed guide, one chapter per screen: chapter -> language -> (title, text)."""

GUIDE: dict[str, dict[str, tuple[str, str]]] = {
    "start": {
        "uz": ("🚀 Boshlash", """1. Telegram → Sozlamalar → «Chatni avtomatlashtirish» (yoki Telegram Business → Chatbotlar).
2. Bot username'ini kiriting va «Xabarlarga javob berish»ni yoqing. Profil funksiyalari kerak bo'lsa, ism, bio, rasm va username ruxsatlarini ham yoqing.
3. Bosh menyu → 📚 Bot bilimi → ma'lumot kiriting.
4. «🧪 Botni sinab ko'rish» bilan tekshiring.
5. 🤖 Javob sozlamalari → «📨 Javob berish usuli»ni tanlang.

«Bu bot Kotib rejimini qo'llamaydi» xatosi chiqsa: @BotFather → botingiz → Bot Settings → Secretary Mode → Turn on."""),
        "ru": ("🚀 Начало", """1. Telegram → Настройки → «Автоматизация чатов» (или Telegram для бизнеса → Чат-боты).
2. Добавьте бота и разрешите отвечать. Для профиля включите права на имя, bio, фото и username.
3. 📚 Что знает бот → заполните информацию.
4. Проверьте кнопкой «🧪 Проверить бота».
5. Выберите «📨 Как отвечать».

Ошибка про режим секретаря: @BotFather → бот → Bot Settings → Secretary Mode → Turn on."""),
        "en": ("🚀 Getting started", """1. Telegram → Settings → Chat automation (or Telegram Business → Chatbots).
2. Add the bot and allow replies. For profile features also allow editing name, bio, photo and username.
3. 📚 Bot knowledge → fill in the information.
4. Check with «🧪 Test the bot».
5. Choose «📨 How to reply».

Secretary Mode error: @BotFather → your bot → Bot Settings → Secretary Mode → Turn on."""),
    },
    "knowledge": {
        "uz": ("📚 Bot bilimi", """Bot faqat siz yozgan ma'lumotga tayanib javob beradi.

🧭 Savollar orqali kiritish — 6 ta savol; keraksizini o'tkazib yuborasiz. Eski matn o'rniga yoziladi.
📝 Ma'lumot yozish — butun matnni bitta xabarda yozasiz. «➕ Qo'shib yozish» davomini qo'shadi, «🗑» o'chiradi.
🧪 Botni sinab ko'rish — mijoz kabi savol berasiz, javob faqat sizga ko'rinadi (1 limit).
❔ Narx va manzil javobi (Start) — mavzuni tanlab javob yozasiz.
⚡ So'zga tayyor javob (Start) — masalan «narx» so'zi kelsa, siz yozgan javob ketadi. AI limiti sarflanmaydi. Ro'yxatdagi 🗑 tugmasi o'chiradi."""),
        "ru": ("📚 Что знает бот", """Бот отвечает только по вашей информации.

🧭 Заполнить по вопросам — 6 вопросов, лишние можно пропустить. Заменяет старый текст.
📝 Написать информацию — весь текст сообщением. «➕ Дописать» добавляет, «🗑» удаляет.
🧪 Проверить бота — ответ видите только вы (1 из лимита).
❔ Ответ о цене и адресе (Start) — выберите тему.
⚡ Ответ на слово (Start) — ваш готовый ответ по ключевому слову, без расхода лимита."""),
        "en": ("📚 Bot knowledge", """The bot answers only from your information.

🧭 Fill in by questions — 6 questions, skip any. Replaces the old text.
📝 Write information — all of it in one message. «➕ Add more» appends, «🗑» deletes.
🧪 Test the bot — only you see the answer (uses 1).
❔ Price and address (Start) — pick a topic and write the answer.
⚡ Keyword replies (Start) — your own answer for a word; no AI limit used."""),
    },
    "replies": {
        "uz": ("🤖 Javob sozlamalari", """📨 Javob berish usuli: «Avval men tasdiqlayman» — sizga taklif keladi, ✅ bosilsa yuboriladi. «Bot o'zi javob bersin» — darhol. «Javob bermasin» — o'chiq.
⏸ Botni to'xtatib turish: 1 soat, 3 soat yoki kun oxirigacha; «Davom ettirish» bilan qaytadi.
🎨 Gapirish uslubi (Start): oddiy, rasmiy, do'stona, qisqa.
⏰ Ish vaqtini belgilash (Start): vaqtni tanlang, keyin faqat ish vaqtida, faqat undan tashqarida yoki har doim javob berishni belgilang.

Bot javobni bilmasa, savol sizga yuboriladi. O'zingiz yozsangiz, o'sha chatda 10 daqiqa jim turadi. Telegram bot faqat oxirgi 24 soatda yozgan chatlarga javob berishiga ruxsat beradi."""),
        "ru": ("🤖 Настройка ответов", """📨 Как отвечать: с вашим подтверждением, автоматически или выключено.
⏸ Остановить на время: 1 час, 3 часа или до конца дня.
🎨 Стиль (Start): обычный, деловой, дружеский, краткий.
⏰ Часы работы (Start): задайте время и когда отвечать.

Если бот не знает ответа, вопрос придёт вам. После вашего ответа он молчит в чате 10 минут. Отвечать можно только в чатах, активных за последние 24 часа."""),
        "en": ("🤖 Reply settings", """📨 How to reply: you approve first, automatic, or off.
⏸ Pause: 1 hour, 3 hours or the rest of the day.
🎨 Tone (Start): normal, formal, friendly, short.
⏰ Work hours (Start): set them and when to reply.

Unknown questions come to you. After you reply yourself, the bot is quiet in that chat for 10 minutes. Replies work only in chats active in the last 24 hours."""),
    },
    "plans": {
        "uz": ("⭐ Tariflar", """Bepul: kuniga 30 javob, 1500 belgi ma'lumot.
🟢 Start: 150 javob, 4000 belgi; tayyor javoblar, ish vaqti, uslub, hisobot.
🔵 Pro: 500 javob, 8000 belgi; Start + profil.
🟣 Business: 2000 javob, 16000 belgi; Pro + guruhlar.

Narxlar «⭐ Tariflar» tugmasida. U yerda 3 kunlik bepul sinov (bir marta) va promokod ham bor. Yuqori tarifga o'tsangiz, qolgan kunlar narxga qarab hisoblab qo'shiladi.
🎁 Do'stni taklif qilish: do'stingiz birinchi marta sotib olsa, sizga 7 kun qo'shiladi.
Tarif tugashidan 3 kun oldin eslatma keladi."""),
        "ru": ("⭐ Тарифы", """Бесплатно: 30 ответов в день, 1500 символов.
🟢 Start: 150 ответов, 4000; быстрые ответы, часы, стиль, отчёт.
🔵 Pro: 500, 8000; Start + профиль.
🟣 Business: 2000, 16000; Pro + группы.

Цены, пробные 3 дня и промокод — в «⭐ Тарифы». При переходе выше остаток пересчитывается по цене.
🎁 За первую покупку друга вы получите 7 дней. Напоминание приходит за 3 дня до конца."""),
        "en": ("⭐ Plans", """Free: 30 replies a day, 1500 characters.
🟢 Start: 150, 4000; keyword replies, hours, tone, report.
🔵 Pro: 500, 8000; Start + profile.
🟣 Business: 2000, 16000; Pro + groups.

Prices, the 3-day trial and promo codes are under «⭐ Plans». Upgrading converts the time left by price.
🎁 A friend's first purchase gives you 7 days. A reminder comes 3 days before the end."""),
    },
    "profile": {
        "uz": ("👤 Profil (Pro)", """«👤 Profilni o'zgartirish» tugmasi. Har bir amal uchun Telegram'da shu ruxsat yoqilgan bo'lishi kerak.

✏️ Ism, 📄 Bio, 🖼 Rasm qo'yish, 🚮 Rasmni olib tashlash, 🔗 Username.
💾 Shablonlar: «Ta'tilda», «Ishda» kabi 6 tagacha ism+bio; bir bosishda qo'llanadi va avtomatik ism/bio almashishini to'xtatadi.
🔄 Bio navbati: 10 tagacha bio har 1, 3, 6 yoki 24 soatda almashadi.
🕒 Bio, 🪪 Ism, 🌗 Rasm o'zi almashsin: ish vaqtida bir xil, ishdan keyin boshqa. Avval «⏰ Ish vaqti»ni kiriting.

Telegram profilni juda tez-tez o'zgartirishni cheklashi mumkin."""),
        "ru": ("👤 Профиль (Pro)", """Кнопка «👤 Изменить профиль». Для каждого действия нужно право в Telegram.

✏️ Имя, 📄 Bio, 🖼 Фото, 🚮 Убрать фото, 🔗 Username.
💾 Шаблоны: до 6 наборов имя+bio, применяются одним нажатием и останавливают авто-смену имени и bio.
🔄 Ротация bio: до 10 вариантов каждые 1, 3, 6 или 24 часа.
🕒 Bio, 🪪 имя, 🌗 фото по расписанию: в работе и после. Сначала задайте часы работы.

Telegram может ограничивать слишком частые изменения."""),
        "en": ("👤 Profile (Pro)", """Button «👤 Edit my profile». Each action needs its permission in Telegram.

✏️ Name, 📄 Bio, 🖼 Photo, 🚮 Remove photo, 🔗 Username.
💾 Templates: up to 6 name+bio sets, one press applies one and stops automatic name/bio changes.
🔄 Rotating bio: up to 10, every 1, 3, 6 or 24 hours.
🕒 Bio, 🪪 name, 🌗 photo on schedule: at work and after. Set work hours first.

Telegram may limit very frequent changes."""),
    },
    "groups": {
        "uz": ("👥 Guruhlar (Business)", """Ulash: «👥 Guruhda javob berish» → «➕ Botni guruhga qo'shish» → botni admin qiling (xabar o'chirish, a'zolarni cheklash, qadash). Keyin ro'yxatdan guruhni bosing. Qo'shilmasa, guruhda /connect yozing.

💬 Javoblar: murojaat qilinganda / har bir xabar / o'chiq. Tasdiqlashsiz yuboriladi.
✅ So'kinish: xabar o'chadi, 3-ogohlantirishda 60 daqiqa cheklov. O'z so'zlaringizni 🚫 orqali qo'shing.
✅ Havola: havola va @username o'chadi.
✅ Spam: 10 soniyada 6 xabar — 10 daqiqa cheklov.
✅ Kirdi-chiqdi xabarlarini tozalash.
🌙 Tungi rejim, 👋 Kutib olish ({{ism}}), 📅 Kunlik e'lon.
✍️ E'lon yozish, 📝 tahrirlash, 📌 qadash, 🗑 o'chirish (oxirgi e'lon).
🤝 Ogohlantirishlarni nollash.

Adminlar jazolanmaydi. Moderatsiya siz guruhda admin bo'lsangizgina ishlaydi. Avtomatik filtr xato qilishi mumkin. Kanal izohlari uchun botni muhokama guruhiga qo'shing.""".replace("{{ism}}", "{ism}")),
        "ru": ("👥 Группы (Business)", """«👥 Ответы в группах» → добавьте бота и сделайте админом (удаление, ограничение, закрепление). Затем нажмите на группу. Если не появилась, напишите в группе /connect.

💬 Ответы: по обращению / на всё / выкл.
✅ Анти-мат: удаление, на 3-м предупреждении мут 60 мин. Свои слова — 🚫.
✅ Анти-ссылки. ✅ Анти-флуд: 6 сообщений за 10 с — мут 10 мин.
✅ Чистка входа/выхода.
🌙 Ночной режим, 👋 Приветствие ({ism}), 📅 Ежедневный пост.
✍️ Пост, 📝 изменить, 📌 закрепить, 🗑 удалить. 🤝 Сброс предупреждений.

Админов бот не наказывает. Модерация работает, пока вы админ группы. Фильтр может ошибаться."""),
        "en": ("👥 Groups (Business)", """«👥 Group replies» → add the bot and make it admin (delete, restrict, pin). Then press the group. If it is missing, write /connect in the group.

💬 Answers: when addressed / every message / off.
✅ Anti-swearing: deletes, 60 min mute on the 3rd warning. Add your words with 🚫.
✅ Anti-links. ✅ Anti-flood: 6 messages in 10 s means a 10 min mute.
✅ Clean join/leave messages.
🌙 Night mode, 👋 Welcome ({ism}), 📅 Daily post.
✍️ Post, 📝 edit, 📌 pin, 🗑 delete. 🤝 Reset warnings.

Admins are never punished. Moderation works while you are a group admin. The filter can be wrong."""),
    },
    "stats": {
        "uz": ("📊 Statistika va yordam", """✅ Bot holati — ulanganmi, rejim, tarif, qolgan limit.
📈 Bugungi hisobot (Start) — javoblar va javobsiz savollar; 21:00 da o'zi ham keladi.
🗓 7 kunlik hisobot — kunma-kun javoblar.
⚙️ Til va yordam: 🌐 til, 💬 taklif va shikoyat, 💳 to'lov muammosi.

Javob kelmasa: 1) ✅ Bot holati; 2) ruxsatlar yoqilganmi; 3) pauza yoki «Javob bermasin» emasmi; 4) ish vaqti cheklovi; 5) kunlik limit."""),
        "ru": ("📊 Статистика и помощь", """✅ Состояние — подключение, режим, тариф, лимит.
📈 Отчёт за день (Start), приходит и в 21:00. 🗓 Отчёт за 7 дней.
⚙️ Язык, отзыв, оплата.

Нет ответа? Проверьте: статус, права, паузу и режим, часы работы, дневной лимит."""),
        "en": ("📊 Statistics and help", """✅ Status — connection, mode, plan, limit.
📈 Today's report (Start), also sent at 21:00. 🗓 7-day report.
⚙️ Language, feedback, payment.

No replies? Check status, permissions, pause and mode, work hours, daily limit."""),
    },
}
