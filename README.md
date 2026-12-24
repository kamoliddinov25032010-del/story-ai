# Story AI: Telegram javobchi bot

Telegram Business ulanishi orqali shaxsiy chatlarga egasi yozgan ma'lumot asosida javob beradi.

- Rejimlar: avval tasdiqlash (standart), avtomatik, o'chirilgan.
- Bilmagan savolni egasiga uzatadi. Egasi o'zi yozsa, shu chatda 10 daqiqa jim turadi.
- Premium qulayliklar (`/name`, `/bio`, `/photo`, `/biotime`, `/hours`, `/quick`, `/style`, `/report`). Profil uchun botga Telegram'da profilni tahrirlash ruxsati kerak. Vaqtlar `USAGE_UTC_OFFSET_HOURS` bo'yicha.
- Tariflar: Start (75 ⭐), Pro (`PREMIUM_STARS`, standart 150 ⭐), Business (400 ⭐); narxlarni admin paneldan o'zgartirish mumkin.
- Barcha funksiyalar tugmalarda. Admin panel tugmasi faqat `ADMIN_TELEGRAM_IDS` dagi foydalanuvchilarga ko'rinadi.
- Guruhlar (Premium): botni guruhga qo'shing; "har bir xabar" rejimi uchun uni admin qiling. Kanal izohlari uchun muhokama guruhiga qo'shing.
- Bepul ko'proq funksiyalar: `/chat` (AI suhbat, bepul kuniga 5 ta, Premium ko'proq), `/quiz` (kunlik savol, ball) va `/score`, `/kurs` (Markaziy bank kursi, USD/EUR/RUB).
- Bepul: kuniga 30 javob, 1500 belgi. Premium (Telegram Stars, 30 kun): 500 javob, 8000 belgi.

## O'rnatish
1. @BotFather → /mybots → bot → Bot Settings → Business Mode (yoki Secretary Mode) → yoqing.
2. O'zgaruvchilar: `TELEGRAM_BOT_TOKEN`, `TEXT_PROVIDER_*` (`.env.example`). Ixtiyoriy: `PREMIUM_STARS`, `SUPPORT_USERNAME`.
3. Ishga tushirish: `cd backend && pip install -r requirements.txt && python -m app.bot.run`
4. Railway'da `/app/data` ga Volume SHART: sozlamalar va sotib olingan Premium shu yerda.

## Cheklovlar
- Haqiqiy Telegram Business ulanishi va Stars to'lovi bilan hali sinalmagan.
- Kanal izohlari guruh orqali ishlaydi (muhokama guruhi). Supabase bu bot bilan ishlamaydi (`SUPABASE_*` o'zgaruvchilari bo'lsa bot ishga tushmaydi). `APP_ENV=production` bo'lsa `DATA_FILE` majburiy.
- Premium avtomatik uzaymaydi. Admin `/refund <id>` oxirgi Stars to'lovini qaytaradi va Premiumni olib tashlaydi.
- Mijoz xabarlari tanlangan AI xizmatiga yuboriladi. Avtomatik rejimda javob havola yoki ro'yxatda bo'lmagan ma'lumot bo'lsa egasiga uzatiladi.
- Bir mijoz soatiga 10 ta AI javobdan ko'pini olmaydi (egasining kvotasini himoya qilish uchun).

Testlar: `cd backend && pip install -r requirements-dev.txt && pytest`. `app/` dagi API, rasm va video modullari eski mini app rejasidan qolgan; bot ularni ishlatmaydi.
