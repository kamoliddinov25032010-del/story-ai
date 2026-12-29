"""Texts of "AI ga buyruq" (bot/agent.py)."""
from __future__ import annotations

# key -> (uz, ru, en)
_ROWS = {
    "agent_intro": (
        "🪄 AI ga buyruq\n\nNima kerakligini oddiy so'z bilan yozing. Masalan:\n"
        "• Guruhim haqida hisobot ber\n• Chatlar haqida hisobot\n• Guruhdagi oxirgi 50 ta xabarni o'chir\n"
        "• Guruhda havola va so'kinishni taqiqla\n• Ish vaqtini 09:00-18:00 qil\n• Narx 500 000 so'm bo'ldi, ma'lumotga qo'sh\n\n"
        "O'chirish va yuborishdan oldin tasdiq so'rayman. Chiqish uchun menyudagi boshqa tugmani bosing.\n"
        "Buyruq va sozlamalaringiz AI xizmatiga yuboriladi.",
        "🪄 Команда для ИИ\n\nНапишите обычными словами, что нужно. Например:\n"
        "• Отчёт по моей группе\n• Отчёт по чатам\n• Удали последние 50 сообщений в группе\n"
        "• Запрети в группе ссылки и мат\n• Часы работы 09:00-18:00\n\n"
        "Перед удалением и отправкой я спрошу подтверждение. Чтобы выйти, нажмите другую кнопку меню.\n"
        "Ваша команда и настройки отправляются в ИИ-сервис.",
        "🪄 AI command\n\nSay what you need in plain words. For example:\n"
        "• Report on my group\n• Report on my chats\n• Delete the last 50 messages in the group\n"
        "• Block links and swearing in the group\n• Set work hours 09:00-18:00\n\n"
        "I ask before deleting or sending anything. Press another menu button to leave.\n"
        "Your command and settings are sent to the AI service."),
    "agent_confirm": ("Quyidagilarni bajaraymi?\n\n{actions}", "Выполнить это?\n\n{actions}", "Shall I do this?\n\n{actions}"),
    "agent_yes": ("✅ Ha, bajar", "✅ Да", "✅ Yes, do it"),
    "agent_no": ("❌ Yo'q", "❌ Нет", "❌ No"),
    "agent_nothing": ("Tushunmadim. Boshqacha yozib ko'ring.", "Не понял. Напишите иначе.", "I did not get that. Try other words."),
    "agent_long": ("Buyruq {limit} belgidan oshmasin.", "Команда не длиннее {limit} знаков.", "Keep the command under {limit} characters."),
    "agent_quota": ("Bugungi AI buyruqlar limiti tugadi.", "Лимит ИИ-команд на сегодня исчерпан.", "Today's AI command limit is used up."),
    "agent_bad": ("⚠️ {action}: «{field}» noto'g'ri yoki topilmadi. Aniqroq yozing.", "⚠️ {action}: неверно или не найдено «{field}».", "⚠️ {action}: “{field}” is wrong or not found."),
    "agent_failed": ("⚠️ {action} bajarilmadi.", "⚠️ {action}: не выполнено.", "⚠️ {action} failed."),
    "agent_no_groups": ("Hali guruh ulanmagan. 👥 Guruhda javob berish bo'limidan qo'shing.", "Группы ещё не подключены.", "No group is connected yet."),
    "agent_no_chats": ("Hali saqlangan mijoz chati yo'q.", "Сохранённых чатов пока нет.", "There are no stored customer chats yet."),
    "agent_clean_empty": (
        "«{title}»: o'chiradigan xabar yo'q. Bot faqat shu funksiya qo'shilgandan keyin o'zi ko'rgan, 48 soatdan yangi xabarlarni o'chira oladi.",
        "«{title}»: удалять нечего. Бот удаляет только увиденные им сообщения моложе 48 часов.",
        "“{title}”: nothing to delete. The bot can only delete messages it has seen, younger than 48 hours."),
    "agent_cleaned": ("🧹 «{title}»: {count} ta xabarni o'chirish yuborildi.", "🧹 «{title}»: отправлено на удаление: {count}.", "🧹 “{title}”: deleting {count} messages."),
    "agent_group": (
        "👥 {title}\nAI javobi: {mode}\n24 soatda: {messages}{full} ta xabar, {people} kishi\n"
        "Jami o'chirilgan: {deleted} · jim qilingan: {muted} · ogohlantirilgan: {warned}\n"
        "So'kinish filtri {swear} · Havola {links} · Flood {flood} · Kirdi-chiqdi tozalash {clean}\n"
        "Tungi rejim {night} · Kunlik post {daily} · Salomlashish {welcome}",
        "👥 {title}\nОтветы ИИ: {mode}\nЗа 24 ч: сообщений {messages}{full}, людей {people}\n"
        "Всего удалено: {deleted} · заглушено: {muted} · предупреждено: {warned}\n"
        "Мат {swear} · Ссылки {links} · Флуд {flood} · Чистка входов {clean}\n"
        "Ночной режим {night} · Ежедневный пост {daily} · Приветствие {welcome}",
        "👥 {title}\nAI replies: {mode}\nLast 24 h: {messages}{full} messages, {people} people\n"
        "Deleted in total: {deleted} · muted: {muted} · warned: {warned}\n"
        "Swear filter {swear} · Links {links} · Flood {flood} · Service cleanup {clean}\n"
        "Night mode {night} · Daily post {daily} · Welcome {welcome}"),
}
AGENT_TEXTS = {lang: {key: row[i] for key, row in _ROWS.items()} for i, lang in enumerate(("uz", "ru", "en"))}

# actions that need a "yes": name -> (uz, ru, en)
LABELS = {
    "set_mode": ("Javob rejimini o'zgartirish", "Сменить режим ответов", "Change the reply mode"),
    "info_set": ("Bot ma'lumotini TO'LIQ almashtirish", "ЗАМЕНИТЬ всю базу знаний", "REPLACE the knowledge base"),
    "info_clear": ("Bot ma'lumotini o'chirish", "Очистить базу знаний", "Clear the knowledge base"),
    "erase_customer_data": ("Barcha mijoz ma'lumotlarini o'chirish", "Удалить все данные клиентов", "Erase all customer data"),
    "quick_delete": ("So'zga javobni o'chirish", "Удалить ответ на слово", "Delete a keyword reply"),
    "answer_question": ("Mijozga javob yuborish", "Отправить ответ клиенту", "Send an answer to a customer"),
    "drop_question": ("Savolni o'chirish", "Удалить вопрос", "Delete a question"),
    "send_draft": ("Tayyor javobni mijozga yuborish", "Отправить черновик клиенту", "Send a draft to the customer"),
    "drop_draft": ("Tayyor javobni o'chirish", "Удалить черновик", "Delete a draft"),
    "remove_photo": ("Profil rasmini o'chirish", "Удалить фото профиля", "Remove the profile photo"),
    "set_username": ("Username'ni o'zgartirish", "Сменить username", "Change the username"),
    "group_post": ("Guruhga e'lon yuborish", "Отправить объявление в группу", "Post to the group"),
    "group_edit_post": ("Oxirgi e'lonni tahrirlash", "Изменить последний пост", "Edit the last post"),
    "group_pin_post": ("Postni qadash", "Закрепить пост", "Pin the post"),
    "group_delete_post": ("Oxirgi e'lonni o'chirish", "Удалить последний пост", "Delete the last post"),
    "group_faq_post": ("Guruhga savollar ro'yxatini joylash", "Опубликовать вопросы в группе", "Post the question list"),
    "group_clean": ("Guruhni tozalash (xabarlar o'chadi)", "Очистить группу (сообщения удалятся)", "Clean the group (messages are deleted)"),
    "group_leave": ("Botni guruhdan chiqarish", "Убрать бота из группы", "Remove the bot from the group"),
    "group_welcome": ("Guruh salomlashuvini o'zgartirish", "Изменить приветствие группы", "Change the group welcome"),
    "group_daily": ("Kunlik postni o'zgartirish", "Изменить ежедневный пост", "Change the daily post"),
    "admin_grant": ("Premium berish", "Выдать Премиум", "Grant Premium"),
    "admin_revoke": ("Premiumni olib tashlash", "Отозвать Премиум", "Revoke Premium"),
    "admin_ban": ("Bloklash", "Заблокировать", "Ban"),
    "admin_unban": ("Blokdan chiqarish", "Разблокировать", "Unban"),
    "admin_refund": ("Stars to'lovini qaytarish", "Вернуть Stars", "Refund Stars"),
    "admin_message": ("Foydalanuvchiga xabar", "Сообщение пользователю", "Message a user"),
    "admin_broadcast": ("HAMMAGA xabar yuborish", "Рассылка ВСЕМ", "Broadcast to EVERYONE"),
    "admin_sub_add": ("Majburiy obunaga qo'shish", "Добавить в обязательную подписку", "Require a subscription"),
    "admin_sub_remove": ("Majburiy obunadan olib tashlash", "Убрать из обязательной подписки", "Stop requiring a subscription"),
    "admin_price": ("Tarif narxini o'zgartirish", "Изменить цену тарифа", "Change a plan price"),
}
