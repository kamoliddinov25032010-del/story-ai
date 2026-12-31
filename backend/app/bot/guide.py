"""The guide: one chapter per button screen. chapter -> language -> (button title, text).

Every chapter exists in every language (tests check this). Texts describe what the code really does:
keep them in sync when a feature, a limit or a price changes. The "finder" chapter reads its button
names from ui_texts, so it stays right after a rename.
"""
from app.bot.ui_texts import MENU_LABELS, SECTION_OF

GUIDE: dict[str, dict[str, tuple[str, str]]] = {
    "start": {
        "uz": ("🚀 Boshlash", """Bot 3 qadamda ishlaydi:

1. Telegram → Sozlamalar → Telegram Business → Chatbotlar. Botni tanlang va «Javob berish» ruxsatini bering.
2. Profil funksiyalari uchun ism, bio, rasm va username ruxsatlarini ham yoqing.
3. 📚 Bot bilimi bo'limida ma'lumot kiriting (kamida 20 belgi), so'ng 🧪 Botni sinab ko'ring.

Keyin 🤖 Javob sozlamalari → 📨 Javob berish usuli bo'limida rejimni tanlang. Boshida «Tasdiqlash» tavsiya etiladi: bot javobni tayyorlaydi, siz yuborasiz.

Xato: «Bu bot Kotib rejimini qo'llamaydi» chiqsa, @BotFather → botingiz → Bot Settings → Secretary Mode → Turn on."""),
        "ru": ("🚀 Начало", """Бот работает в 3 шага:

1. Telegram → Настройки → Telegram для бизнеса → Чат-боты. Выберите бота и разрешите ответы.
2. Для функций профиля разрешите также имя, bio, фото и username.
3. В разделе 📚 Что знает бот заполните информацию (минимум 20 символов), затем нажмите 🧪 Проверить бота.

Потом 🤖 Настройка ответов → 📨 Как отвечать: выберите режим. В начале рекомендуем «С подтверждением»: бот готовит ответ, вы отправляете.

Ошибка «Бот не поддерживает режим секретаря»: @BotFather → бот → Bot Settings → Secretary Mode → Turn on."""),
        "en": ("🚀 Getting started", """The bot works in 3 steps:

1. Telegram → Settings → Telegram Business → Chatbots. Pick the bot and allow it to reply.
2. For profile features also allow editing name, bio, photo and username.
3. In 📚 Bot knowledge enter the information (at least 20 characters), then press 🧪 Test the bot.

Then go to 🤖 Reply settings → 📨 How to reply. We recommend «Approve first» at the start: the bot prepares the reply, you send it.

Secretary Mode error: @BotFather → your bot → Bot Settings → Secretary Mode → Turn on."""),
    },
    "knowledge": {
        "uz": ("📚 Bot bilimi", """Bot faqat siz kiritgan ma'lumotga tayanib javob beradi. Ma'lumotda yo'q narx yoki vaqtni u o'ylab topmaydi.

🧭 Savollar orqali — 6 ta savol: faoliyat, narx, manzil, ish vaqti, aloqa, qo'shimcha. «-» yozsangiz savol o'tkaziladi.
📝 Ma'lumot yozish — hammasini bitta xabarda yozasiz. Qo'shish uchun ➕ tugmasi.
🗑 Tozalash — ma'lumotni o'chiradi (tasdiqlash so'raladi).

Hajm: Bepul 1500, Start 4000, Pro 8000, Business 16000 belgi.

❔ Tayyor javoblar (Premium) — narx, manzil, ish vaqti, aloqa, chegirma savollari uchun tayyor javob. Bir marta yozasiz, bot har safar shu javobni beradi.
⚡ So'zga javob (Premium) — o'zingiz tanlagan so'z bo'yicha javob. Masalan «yo'l» so'zi → «Manzil: Chilonzor, 5-uy».

Yaxshi ma'lumot: qisqa va aniq yozing. Narx, manzil, ish vaqti va aloqa alohida qatorda bo'lsa, bot to'g'ri javob beradi."""),
        "ru": ("📚 Что знает бот", """Бот отвечает только на основе информации, которую вы ввели. Цену или время, которых нет в тексте, он не придумывает.

🧭 По вопросам — 6 вопросов: деятельность, цены, адрес, часы работы, контакты, дополнительно. «-» пропускает вопрос.
📝 Написать информацию — всё одним сообщением. Добавить — кнопка ➕.
🗑 Очистить — удаляет информацию (с подтверждением).

Объём: Бесплатно 1500, Start 4000, Pro 8000, Business 16000 символов.

❔ Готовые ответы (Premium) — ответы на цену, адрес, часы, контакты, скидки. Пишете один раз, бот отвечает так каждый раз.
⚡ Ответ на слово (Premium) — ответ на выбранное слово. Например, слово «дорога» → «Адрес: Чиланзар, дом 5».

Совет: пишите коротко и по делу. Цена, адрес, часы и контакты на отдельных строках — бот отвечает точнее."""),
        "en": ("📚 Bot knowledge", """The bot answers only from the information you entered. It does not invent prices or times that are not in the text.

🧭 Fill in by questions — 6 questions: activity, prices, address, hours, contact, extra. Send «-» to skip one.
📝 Write information — everything in one message. To add more, use ➕.
🗑 Clear — deletes the information (asks for confirmation).

Size: Free 1500, Start 4000, Pro 8000, Business 16000 characters.

❔ Ready answers (Premium) — answers for price, address, hours, contact and discount questions. Write once, the bot gives that answer every time.
⚡ Keyword reply (Premium) — an answer for a word you choose. For example «road» → «Address: Chilonzor, building 5».

Tip: write short and clear. Price, address, hours and contacts on separate lines make the answers more accurate."""),
    },
    "replies": {
        "uz": ("🤖 Javob sozlamalari", """📨 Javob berish usuli:
• Tasdiqlash — bot javob tayyorlaydi, siz yuborasiz.
• Avtomatik — bot o'zi javob beradi.
• O'chirilgan — bot jim turadi.

⏸ Vaqtincha to'xtatish: 1 soat, 3 soat yoki kun oxirigacha. Bot holati ekranida ⏸ 1 soat pauza tugmasi ham bor.
✍️ Siz o'zingiz yozsangiz, bot shu chatda 10 daqiqa jim turadi.
🔇 Bitta mijoz bilan o'zingiz gaplashmoqchi bo'lsangiz, draft tugmasidagi 🔇 bilan 24 soat jim qiling.

🎨 Uslub (Premium): rasmiy, do'stona yoki qisqa.
⏰ Ish vaqti (Premium): «09:00-18:00» kabi yozing. Keyin javob berish vaqtini tanlang: ish vaqtida yoki undan tashqarida.

🛡 Himoya: bitta mijoz bir soatda 10 tadan ko'p AI javob ololmaydi. Bot ma'lumotda yo'q raqam yoki havolani yubormaydi: shunday javob egasiga uzatiladi."""),
        "ru": ("🤖 Настройка ответов", """📨 Как отвечать:
• С подтверждением — бот готовит ответ, отправляете вы.
• Автоматически — бот отвечает сам.
• Выключено — бот молчит.

⏸ Пауза: 1 час, 3 часа или до конца дня. На экране «Состояние бота» есть кнопка ⏸ Пауза 1 час.
✍️ Если вы ответили сами, бот молчит в этом чате 10 минут.
🔇 Хотите сами поговорить с клиентом — нажмите 🔇 на черновике: бот молчит с ним 24 часа.

🎨 Стиль (Premium): деловой, дружеский или краткий.
⏰ Часы работы (Premium): напишите «09:00-18:00». Затем выберите, отвечать в рабочее время или вне его.

🛡 Защита: один клиент не получит больше 10 ответов ИИ в час. Если в ответе бота есть цена или номер, которых нет в вашей информации, ответ не отправляется, а вопрос передаётся вам."""),
        "en": ("🤖 Reply settings", """📨 How to reply:
• Approve first — the bot prepares the reply, you send it.
• Automatic — the bot replies by itself.
• Off — the bot stays silent.

⏸ Pause: 1 hour, 3 hours or until the end of the day. The Bot status screen also has a ⏸ Pause 1 hour button.
✍️ If you reply yourself, the bot stays silent in that chat for 10 minutes.
🔇 Want to talk to a customer yourself? Press 🔇 on a draft: the bot stays silent with them for 24 hours.

🎨 Tone (Premium): formal, friendly or short.
⏰ Work hours (Premium): write «09:00-18:00». Then choose whether to reply during or outside working hours.

🛡 Safety: one customer cannot get more than 10 AI replies per hour. If a reply contains a price or number that is not in your information, it is not sent and the question goes to you."""),
    },
    "questions": {
        "uz": ("❓ Savollar va draftlar", """Bot javob bera olmagan savol sizga keladi: «❗ ... ga o'zingiz javob bering».

📝 Javob yozish — shu tugma bilan javobni botdan yozing. U mijozga yuboriladi (biznes chatga yoki guruhga).
🗑 — savolni ro'yxatdan o'chiradi.
📥 Savollar — asosiy menyudagi tugma: javob kutayotgan savollar ro'yxati (oxirgi 20 ta).

Draft (tasdiqlash rejimida) tugmalari:
✅ Yuborish — javobni mijozga jo'natadi.
❌ Bekor — javobni tashlaydi.
✏️ Tahrirlash — matnni o'zgartirasiz, keyin yuborasiz.
🔇 24 soat jim — bu mijozga bot 24 soat javob bermaydi.

🔊 Jim chatlar — Bot holati ekranida ro'yxat. Bosib, botni qayta yoqing.

📈 Har kuni 21:00 da (mahalliy vaqt) hisobot keladi: nechta javob berilgani va javobsiz savollar."""),
        "ru": ("❓ Вопросы и черновики", """Вопрос, на который бот не смог ответить, приходит вам: «❗ ... ответьте сами».

📝 Ответить — кнопка, с которой вы пишете ответ из бота. Он уйдёт клиенту (в бизнес-чат или в группу).
🗑 — удаляет вопрос из списка.
📥 Вопросы — кнопка в главном меню: список вопросов, ждущих ответа (последние 20).

Кнопки черновика (в режиме подтверждения):
✅ Отправить — ответ уходит клиенту.
❌ Отмена — ответ отбрасывается.
✏️ Изменить — правите текст и отправляете.
🔇 24 часа тишины — бот 24 часа не отвечает этому клиенту.

🔊 Чаты на паузе — список на экране состояния. Нажмите, чтобы включить бота снова.

📈 Каждый день в 21:00 (по местному времени) приходит отчёт: сколько ответов дано и какие вопросы остались без ответа."""),
        "en": ("❓ Questions and drafts", """A question the bot could not answer comes to you: «❗ ... Please answer yourself».

📝 Reply — a button to write the answer from the bot. It goes to the customer (business chat or group).
🗑 — removes the question from the list.
📥 Questions — a button on the main keyboard: the list of questions waiting for an answer (last 20).

Draft buttons (approve-first mode):
✅ Send — the reply goes to the customer.
❌ Drop — the reply is thrown away.
✏️ Edit — change the text, then send it.
🔇 Silent 24h — the bot does not reply to this customer for 24 hours.

🔊 Paused chats — a list on the Bot status screen. Tap one to turn the bot back on.

📈 Every day at 21:00 (local time) you get a report: how many replies were given and which questions are still unanswered."""),
    },
    "plans": {
        "uz": ("💎 Tariflar", """Tariflar (30 kun):
⭐ Start — 75 ⭐
⭐ Pro — 150 ⭐
⭐ Business — 400 ⭐
Narxlar o'zgarishi mumkin. Sotib olish: /premium yoki Mini App → Yana → Tariflar. To'lov Telegram Stars bilan, tarif to'lovdan keyin darhol yoqiladi.

Kunlik javob limiti: Bepul 30, Start 150, Pro 500, Business 2000.

🎁 Bepul sinov: bir marta 3 kun Pro.
👥 Do'st taklif: do'stingiz birinchi marta to'lov qilsa, sizga 7 kun qo'shiladi. Havola: /invite.
🎟 Promokod: 💎 Premium ekranida «Promokod» tugmasi.

Tarif tugashidan 3 kun oldin eslatma keladi. Premium avtomatik uzaymaydi.
Faol yuqori tarif ustiga pastroq tarif sotib olinmaydi. Tarif o'zgarganda qolgan vaqt hisobga olinadi.
Pulni qaytarish yoki to'lov savollari: /paysupport."""),
        "ru": ("💎 Тарифы", """Тарифы (30 дней):
⭐ Start — 75 ⭐
⭐ Pro — 150 ⭐
⭐ Business — 400 ⭐
Цены могут меняться. Покупка: /premium или Mini App → Ещё → Тарифы. Оплата Telegram Stars, тариф включается сразу после оплаты.

Дневной лимит ответов: Бесплатно 30, Start 150, Pro 500, Business 2000.

🎁 Пробный период: один раз 3 дня Pro.
👥 Пригласите друга: если он впервые оплатит тариф, вам добавят 7 дней. Ссылка: /invite.
🎟 Промокод: кнопка «Промокод» на экране 💎 Премиум.

За 3 дня до конца тарифа придёт напоминание. Премиум не продлевается автоматически.
Нельзя купить более низкий тариф поверх действующего высокого. При смене тарифа оставшееся время учитывается.
Возврат и вопросы об оплате: /paysupport."""),
        "en": ("💎 Plans", """Plans (30 days):
⭐ Start — 75 ⭐
⭐ Pro — 150 ⭐
⭐ Business — 400 ⭐
Prices may change. Buy with /premium or in Mini App → More → Plans. Paid in Telegram Stars; the plan is switched on right after payment.

Daily reply limit: Free 30, Start 150, Pro 500, Business 2000.

🎁 Free trial: once, 3 days of Pro.
👥 Invite a friend: when a friend pays for the first time, you get 7 days. Your link: /invite.
🎟 Promo code: the «Promo code» button on the 💎 Premium screen.

A reminder comes 3 days before the plan ends. Premium does not renew by itself.
A lower plan cannot be bought over an active higher one. When the plan changes, the remaining time is counted.
Refunds and payment questions: /paysupport."""),
    },
    "profile": {
        "uz": ("👤 Profil", """Profil funksiyalari (Pro va yuqori) Telegram'da berilgan ruxsatlarga bog'liq: ism, bio, rasm, username.

✏️ Ism, bio, rasm, username — tugma bosing va yangi qiymatni yozing. Rasmni 🚮 bilan olib tashlash mumkin.
💾 Shablonlar — ism, familiya va bioni saqlab, bir bosishda qo'llang (6 tagacha).
🔄 Bio navbati — ro'yxatdagi bio'lar belgilangan soatda almashadi (1, 3, 6 yoki 24 soat).
🌗 Ish vaqtida / bo'sh vaqtida — ism, rasm va bio ish vaqtiga qarab o'zi almashadi. Avval ⏰ Ish vaqtini belgilang.

Chegaralar: bio 140 belgi, ism 64 belgi. Qiymat qabul qilinmasa, bot sababini aytadi."""),
        "ru": ("👤 Профиль", """Функции профиля (Pro и выше) зависят от прав, выданных в Telegram: имя, bio, фото, username.

✏️ Имя, bio, фото, username — нажмите кнопку и напишите новое значение. Фото удаляется кнопкой 🚮.
💾 Шаблоны — сохраняйте имя, фамилию и bio и применяйте в одно нажатие (до 6).
🔄 Ротация bio — bio из списка меняется в заданный интервал (1, 3, 6 или 24 часа).
🌗 В рабочее / нерабочее время — имя, фото и bio меняются сами по часам работы. Сначала задайте ⏰ Часы работы.

Ограничения: bio до 140 символов, имя до 64. Если значение не подходит, бот скажет почему."""),
        "en": ("👤 Profile", """Profile features (Pro and up) depend on the rights you gave in Telegram: name, bio, photo, username.

✏️ Name, bio, photo, username — press the button and type the new value. Remove the photo with 🚮.
💾 Templates — save first name, last name and bio, apply in one tap (up to 6).
🔄 Rotating bio — bios from your list change every 1, 3, 6 or 24 hours.
🌗 Work / off hours — name, photo and bio switch by themselves with your working hours. Set ⏰ Work hours first.

Limits: bio up to 140 characters, name up to 64. If a value is rejected, the bot tells you why."""),
    },
    "groups": {
        "uz": ("👥 Guruhlar (Premium)", """Botni guruhga qo'shing, so'ng guruhda /connect yozing (faqat admin). Guruh sozlamalar ro'yxatiga tushadi.

💬 Javob rejimi: faqat «@bot» deyilganda, har bir xabarda yoki o'chirilgan.
🛡 Moderatsiya: so'kinish ro'yxati (o'zingiz so'zlarni qo'shasiz), havola taqiqi, flood (10 soniyada 6 xabar → 10 daqiqa jim), kirish-chiqish xabarlarini tozalash.
⚠️ Ogohlantirish: 3 marta → 60 daqiqa jim. 🤝 bilan ogohlantirishlarni nollash.
🌙 Tungi rejim: belgilangan soatlarda spamni o'chiradi.
👋 Xush kelibsiz: yangi a'zolarga matn ({ism} o'rniga ismlari yoziladi).
📅 Kunlik post: belgilangan vaqtda matn yuboradi.
✍️ Post, ✏️ Tahrir, 📌 Pin, 🗑 O'chirish — oxirgi post bilan ishlaydi.
❌ Guruhni uzish — bot guruhdan chiqadi.

Bot guruhda admin bo'lishi kerak (xabar o'chirish, muzlatish va pin uchun)."""),
        "ru": ("👥 Группы (Premium)", """Добавьте бота в группу и напишите там /connect (только админ). Группа появится в ваших настройках.

💬 Режим ответов: только когда пишут «@бот», на каждое сообщение или выключено.
🛡 Модерация: список запрещённых слов (добавляете сами), запрет ссылок, флуд (6 сообщений за 10 секунд → 10 минут тишины), удаление сообщений о входе и выходе.
⚠️ Предупреждения: 3 раза → 60 минут тишины. Кнопка 🤝 обнуляет предупреждения.
🌙 Ночной режим: в заданные часы удаляет спам.
👋 Приветствие: текст для новых участников ({ism} заменяется на имена).
📅 Ежедневный пост: публикует текст в заданное время.
✍️ Пост, ✏️ Изменить, 📌 Закрепить, 🗑 Удалить — работают с последним постом.
❌ Отключить группу — бот выходит из группы.

Бот должен быть админом группы (для удаления, ограничения и закрепления)."""),
        "en": ("👥 Groups (Premium)", """Add the bot to a group, then type /connect there (admins only). The group appears in your settings.

💬 Reply mode: only when «@bot» is mentioned, on every message, or off.
🛡 Moderation: a word list (you add your own words), link ban, flood (6 messages in 10 seconds → 10 minutes mute), removing join and leave messages.
⚠️ Warnings: 3 warnings → 60 minutes mute. The 🤝 button resets warnings.
🌙 Night mode: removes spam during the hours you set.
👋 Welcome: a text for new members ({ism} is replaced with their names).
📅 Daily post: publishes a text at a set time.
✍️ Post, ✏️ Edit, 📌 Pin, 🗑 Delete — work on the last post.
❌ Disconnect group — the bot leaves the group.

The bot must be a group admin (to delete messages, restrict users and pin)."""),
    },
    "growth": {
        "uz": ("📈 Natijalar va o'sish", """Bot sizga natijani ko'rsatadi:

• 📅 Haftalik xulosa — javoblar, javobsiz savollar, javob ulushi va tejalgan vaqt. Statistika bo'limidagi «📅 Haftalik xulosa» tugmasi bilan istalgan vaqt ko'rishingiz mumkin. Har dushanba xulosa o'zi keladi.

• 💡 Takroriy savollar — mijozlar bir xil savolni 3 marta so'rasa va bilim bazasida javob bo'lmasa, bot sizga xabar beradi. Javobni /info orqali qo'shing. «🤖 AI javob taslagi» tugmasi AI taslagini beradi. Taslak faqat sizga ko'rinadi, «Bilim bazasiga qo'shish» ni bossangizgina saqlanadi. Mijozlarga hech narsa o'zi yuborilmaydi.

• ⏳ Sovib qolgan mijozlar — narx so'ragan va 48 soat javob olmagan mijoz uchun bot follow-up matni taklif qiladi. Matnni o'zingiz nusxalab yuborasiz, bot mijozga o'zi yozmaydi.

• 📚 Tayyor shablonlar — bilim bo'limidagi «📚 Tayyor shablonlar» tugmasi: kurs, go'zallik salon, do'kon, klinika, restoran yoki ustaxona uchun tayyor matn. Shablon faqat bilim bazangiz bo'sh bo'lganda qo'shiladi.

• 🎉 Yutuqlar — 10, 50, 100, 500, 1000 va 5000 ta javobda bot tabriklaydi va tejalgan vaqtni aytadi.

• 🔎 Inline javoblar — istalgan chatda bot nomini va kalit so'zni yozsangiz (masalan «@bot narx»), sizning tayyor javoblaringiz chiqadi. Bu Telegram'ning o'z rejimi, shuning uchun matn orqali ishlaydi. BotFather'da inline rejim yoqilgan bo'lishi kerak.

• 👥 Guruhda — guruh panelidagi «📋 Savollar ro'yxatini guruhga joylash» tugmasi tez-tez so'raladigan savollarni guruhga chiqaradi.
""", ),
        "ru": ("📈 Результаты и рост", """Бот показывает вам результат:

• 📅 Недельный итог — ответы, вопросы без ответа, доля ответов и сэкономленное время. Открыть можно в любой момент кнопкой «📅 Недельный итог» в статистике. Каждый понедельник итог приходит сам.

• 💡 Частые вопросы — если клиенты 3 раза задали один вопрос и в базе знаний нет ответа, бот сообщит вам. Добавьте ответ через /info.

• ⏳ Остывшие клиенты — если клиент спросил о цене и 48 часов не получил ответа, бот предложит текст follow-up. Вы копируете и отправляете его сами: бот клиенту ничего не пишет.

• 📚 Готовые шаблоны — кнопка «📚 Готовые шаблоны» в разделе знаний: тексты для курсов, салонов, магазинов и клиник. Шаблон добавляется, только если база знаний пуста.

• 🔎 Inline-ответы — в любом чате наберите имя бота и ключевое слово (например «@bot цена»), и появятся ваши готовые ответы. Это встроенный режим Telegram, поэтому он работает через набор текста. В BotFather должен быть включён inline-режим.

• 👥 В группе — кнопка «📋 Опубликовать вопросы в группе» в панели группы выкладывает частые вопросы в чат.
""", ),
        "en": ("📈 Results and growth", """The bot shows you the results:

• 📅 Weekly summary — replies, unanswered questions, reply rate and time saved. Open it any time with the «📅 Weekly summary» button in Statistics. It also arrives by itself every Monday.

• 💡 Repeated questions — when customers ask the same question 3 times and the knowledge base has no answer, the bot tells you. Add the answer with /info.

• ⏳ Cooling leads — when a customer asked about the price and got no answer for 48 hours, the bot suggests a follow-up text. You copy and send it yourself; the bot never writes to the customer on its own.

• 📚 Ready-made templates — the «📚 Ready-made templates» button in Knowledge: texts for a course, salon, shop, clinic, restaurant or repair shop. A template is added only when the knowledge base is empty.

• 🔎 Inline answers — in any chat, type the bot's name and a keyword (for example «@bot price») and your ready-made answers appear. This is Telegram's own inline mode, so it works by typing. Inline mode must be enabled in BotFather.

• 👥 In a group — the «📋 Post questions to the group» button in the group panel posts the frequently asked questions to the chat.
""", ),
    },
    "extras": {
        "uz": ("📊 Statistika va qo'shimcha", """📊 Statistika:
✅ Holat — ulanish, rejim, tarif, qolgan limit, javob kutilayotganlar.
🗓 7 kunlik hisobot — kunma-kun javoblar soni.
📈 Kunlik hisobot — har kuni 21:00 da.

🎮 Qiziqarli:
💬 /chat — AI bilan suhbat (kuniga 5 ta, Premium ko'proq). /reset — suhbatni boshidan boshlash.
🎯 /quiz — kunlik savol. 🏆 /score — ballaringiz.
💱 /kurs — Markaziy bank kursi (USD, EUR, RUB).

⚙️ Yordam:
💡 /feedback — taklif yoki xato haqida yozing, administratorga boradi.
🌐 ⚙️ Til va yordam bo'limida tilni almashtirish.

🔒 Maxfiylik: kiritgan ma'lumotingiz va mijoz xabarlari javob yaratish uchun tanlangan AI xizmatiga yuboriladi. Bot ma'lumotni o'z serverida saqlaydi. Administrator panelida ID, ism, tarif, oxirgi faollik va fikrlaringiz ko'rinadi."""),
        "ru": ("📊 Статистика и прочее", """📊 Статистика:
✅ Состояние — подключение, режим, тариф, остаток лимита, вопросы, ждущие ответа.
🗓 Отчёт за 7 дней — ответы по дням.
📈 Ежедневный отчёт — каждый день в 21:00.

🎮 Развлечения:
💬 /chat — разговор с ИИ (5 в день, в Premium больше). /reset — начать разговор заново.
🎯 /quiz — вопрос дня. 🏆 /score — ваши баллы.
💱 /kurs — курс Центрального банка (USD, EUR, RUB).

⚙️ Помощь:
💡 /feedback — предложение или ошибка, сообщение уйдёт администратору.
🌐 Язык — в разделе ⚙️ Язык и помощь.

🔒 Конфиденциальность: введённая вами информация и сообщения клиентов отправляются выбранному сервису ИИ, чтобы составить ответ. Бот хранит данные на своём сервере. В панели администратора видны ID, имя, тариф, последняя активность и ваши отзывы."""),
        "en": ("📊 Statistics and extras", """📊 Statistics:
✅ Status — connection, mode, plan, remaining limit, questions waiting for an answer.
🗓 7-day report — replies per day.
📈 Daily report — every day at 21:00.

🎮 Fun:
💬 /chat — chat with AI (5 a day, more with Premium). /reset — start the chat over.
🎯 /quiz — question of the day. 🏆 /score — your points.
💱 /kurs — central bank rates (USD, EUR, RUB).

⚙️ Help:
💡 /feedback — a suggestion or a bug, it goes to the administrator.
🌐 Language — in the ⚙️ Language and help section.

🔒 Privacy: the information you enter and customer messages are sent to the AI service you use to write replies. The bot keeps data on its own server. The administrator panel shows IDs, names, plans, last activity and your feedback."""),
    },
    "agent": {
        "uz": ("🪄 AI ga buyruq", """Bosh menyudagi tugma. Nima kerakligini oddiy so'z bilan yozasiz, bot o'zi bajaradi.

Misollar:
• Guruhim haqida hisobot ber
• Chatlar haqida hisobot
• Guruhdagi oxirgi 50 ta xabarni o'chir
• Ish vaqtini 09:00-18:00 qil
• Ma'lumotga qo'sh: narx 500 000 so'm

O'chirish, e'lon qilish va yuborishdan oldin bot tasdiq so'raydi. Tarif cheklovlari saqlanadi.
Kunlik limit: Bepul 10, Start 40, Pro 100, Business 300 ta buyruq.
Guruhni tozalash: bot faqat o'zi ko'rgan, 48 soatdan yangi xabarlarni o'chiradi va guruhda admin bo'lishi kerak."""),
        "ru": ("🪄 Команда для ИИ", """Кнопка в главном меню. Напишите обычными словами, что нужно, и бот сделает это.

Примеры:
• Отчёт по моей группе
• Отчёт по чатам
• Удали последние 50 сообщений в группе
• Часы работы 09:00-18:00
• Добавь в информацию: цена 500 000

Перед удалением, публикацией и отправкой бот спрашивает подтверждение. Ограничения тарифа действуют.
Лимит в день: Free 10, Start 40, Pro 100, Business 300 команд.
Очистка группы: бот удаляет только увиденные им сообщения моложе 48 часов и должен быть админом."""),
        "en": ("🪄 AI command", """A button on the main menu. Say what you need in plain words and the bot does it.

Examples:
• Report on my group
• Report on my chats
• Delete the last 50 messages in the group
• Set work hours 09:00-18:00
• Add to the information: the price is 500 000

The bot asks before deleting, publishing or sending. Plan limits still apply.
Daily limit: Free 10, Start 40, Pro 100, Business 300 commands.
Group cleaning: only messages the bot has seen, younger than 48 hours; the bot must be an admin."""),
    },
    "news": {
        "uz": ("📰 Yangiliklar va 📱 Mini App", """📰 Yangiliklar — bosh menyudagi tugma: so'nggi 5 ta e'lon va video. «Oldingi yangiliklar» bilan eskilarini ko'ring, 🔕 bilan e'lon xabarlarini o'chiring.

📱 Mini App ichida:
• Javobni sinash — bot mijozga nima deyishini ko'rasiz.
• Tariflar — limitlar, sotib olish, sinov, promokod.
• AI ga buyruq — buyruq yozasiz, javob botdagi chatga keladi.
• Yangiliklar — e'lonlarni o'qish, video va fayllarni chatga yuborish.
• Qo'llanma — shu bo'limlar.
• Savol ovchisi — otishma o'yin. Barmoqni suring, o'q o'zi otiladi. «AI» uch tomonga otadi, 🛡 qalqon, 💥 hammasiga javob. Har 3-bosqichda «Katta buyurtma» keladi."""),
        "ru": ("📰 Новости и 📱 Mini App", """📰 Новости — кнопка в главном меню: последние 5 объявлений и видео. Кнопка «Предыдущие новости» показывает старые, 🔕 отключает рассылку.

📱 В Mini App:
• Проверка ответа — что бот ответит клиенту.
• Тарифы — лимиты, покупка, пробный период, промокод.
• Команда для ИИ — пишете команду, ответ приходит в чат с ботом.
• Новости — читать объявления, получать видео и файлы в чат.
• Инструкция — эти разделы.
• Охотник за вопросами — стрелялка. Ведите пальцем, выстрелы идут сами. «AI» стреляет в три стороны, 🛡 щит, 💥 ответ всем. Каждый 3-й уровень — «Большой заказ»."""),
        "en": ("📰 News and 📱 Mini App", """📰 News — a main menu button: the latest 5 announcements and videos. «Older news» shows earlier ones, 🔕 stops the announcement messages.

📱 In the Mini App:
• Test a reply — see what the bot would tell a customer.
• Plans — limits, buying, trial, promo code.
• AI command — type a command, the answer comes to the bot chat.
• News — read announcements, get videos and files in the chat.
• Guide — these chapters.
• Question Hunter — a shooting game. Drag to move, firing is automatic. «AI» shoots three ways, 🛡 shield, 💥 answers everything. A «Big order» arrives every 3rd level."""),
    },
}


# "What do you want to do?": a need, then the path to the button (category → button), in every language.
_NEEDS = [
    (("Javob berish usulini o'zgartirish", "Изменить, как отвечать", "Change how the bot replies"), "mode"),
    (("Bot nimani bilishini o'zgartirish", "Изменить, что знает бот", "Change what the bot knows"), "info"),
    (("Javob bera olmagan savollarga javob berish", "Ответить на вопросы, на которые бот не ответил",
      "Answer the questions the bot could not"), "questions"),
    (("Tez-tez so'raladigan savollarga tayyor javob", "Готовый ответ на частый вопрос",
      "A ready answer to a common question"), "faq"),
    (("Botni vaqtincha to'xtatish", "Остановить бота на время", "Pause the bot for a while"), "pause"),
    (("Ish vaqtini belgilash", "Задать часы работы", "Set work hours"), "hours"),
    (("Botni sinab ko'rish", "Проверить бота", "Test the bot"), "test"),
    (("Bot ishlayotganini va bugungi natijani ko'rish", "Проверить работу бота и итоги за день",
      "See whether the bot runs and today's results"), "status"),
    (("Mini App ni ochish", "Открыть Mini App", "Open the Mini App"), "miniapp"),
    (("So'z bilan buyruq berish", "Управлять ботом словами", "Control the bot in your own words"), "agent"),
    (("Yangiliklarni ko'rish", "Посмотреть новости", "Read the news"), "news"),
    (("Biznes sohasini tanlash", "Выбрать сферу бизнеса", "Choose the business type"), "biztype"),
    (("Yangi mijozga salom yuborish", "Приветствие новых клиентов", "Greet new customers"), "greet"),
    (("Premium sotib olish", "Купить Премиум", "Buy Premium"), "premium"),
    (("To'lov bilan muammo", "Проблема с оплатой", "A payment problem"), "paysupport"),
]
_LANG_INDEX = {"uz": 0, "ru": 1, "en": 2}
_FINDER_TITLE = {"uz": "🧭 Nima qilmoqchisiz?", "ru": "🧭 Что вы хотите сделать?", "en": "🧭 What do you want to do?"}
_FINDER_INTRO = {
    "uz": "Kerakli ishni toping. Yo'l bo'lim, so'ng tugma bo'lib ko'rsatilgan:",
    "ru": "Найдите нужное действие. Путь показан как раздел, затем кнопка:",
    "en": "Find what you need. The path shows the section, then the button:",
}


def _finder() -> dict[str, tuple[str, str]]:
    chapter = {}
    for lang, index in _LANG_INDEX.items():
        lines = []
        for needs, action in _NEEDS:
            button = MENU_LABELS[action][index]
            category = SECTION_OF.get(action)
            path = f"{MENU_LABELS[category][index]} → {button}" if category else button
            lines.append(f"• {needs[index]}: {path}")
        chapter[lang] = (_FINDER_TITLE[lang], _FINDER_INTRO[lang] + "\n\n" + "\n".join(lines))
    return chapter


GUIDE = {"start": GUIDE.pop("start"), "finder": _finder(), **GUIDE}

