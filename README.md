# Story AI: Telegram javobchi bot

Telegram Business ulanishi orqali shaxsiy chatlarga egasi yozgan ma'lumot asosida javob beradi. Barcha funksiyalar tugmalarda, buyruq yozish shart emas.

## Asosiy imkoniyatlar
- **🪄 AI ga buyruq:** bosh menyudagi tugma. Egasi oddiy so'z bilan yozadi ("guruhim haqida hisobot ber", "chatlar hisoboti", "guruhni tozala"), AI botning funksiyalarini o'zi ishlatadi. O'chirish, e'lon qilish va yuborishdan oldin tasdiq so'raydi. Guruhni tozalash faqat bot ko'rgan, 48 soatdan yangi xabarlarga ishlaydi (bot admin bo'lsin). Limit: bepul kuniga 10 buyruq. Ishlashi uchun `TEXT_PROVIDER_*` sozlangan bo'lishi kerak. Tozalash uchun bot ulangan guruhlardagi xabar va yuboruvchi ID raqamlarini saqlaydi (matnini emas, guruhiga oxirgi 500 ta).
- **Majburiy obuna (admin panel → 📢):** botni kanal yoki guruhga admin qiling, so'ng kanal xabarini botga uzating yoki @username / ID yuboring. Admin bo'lmagan foydalanuvchi obuna bo'lmaguncha botdagi tugma, buyruq va Mini App ishlamaydi. Mijozlarga avtomatik javoblar va guruh funksiyalari to'xtamaydi. Ko'pi bilan 10 ta.\n- **📰 Yangiliklar:** bosh menyudagi bo'lim, oxirgi 5 ta yangilikni ko'rsatadi. Admin panel → 📰: video, rasm, fayl, audio yoki matn qo'shish, hammaga yuborish (📣) va o'chirish (🗑). Boshlang'ich video: `backend/app/bot/media/news.mp4`.
- **Javob rejimlari:** tasdiqlash (standart), avtomatik, o'chirilgan. Holat ekranidan bir tugma bilan almashadi.
- **Draft tugmalari:** ✅ Yuborish, ❌ Bekor qilish, ✏️ Tahrirlash (yuborishdan oldin matnni o'zgartirish), 🔇 Bu mijozga 24 soat jim (siz o'zingiz javob berasiz).
- **Javob kutayotgan savollar:** bot bilmagan savollar ro'yxatda turadi. 📝 Javob yozish tugmasi bilan javobni botdan turib mijozga yuborasiz, 🗑 bilan o'chirasiz.
- **Holat ekrani:** ⚙️ Javob rejimi va ⏸ 1 soat pauza tugmalari, jim chatlar ro'yxati.
- **Shaxsiy chat:** egasi o'zi yozsa, shu chatda 10 daqiqa bot jim turadi.
- **Premium:** hammasi tugmalar orqali (`/menu` → Ma'lumotlar, Holat, Qulayliklar). Matn buyruqlari (`/name`, `/bio`, `/hours`, `/quick`, `/style`, `/report`, `/faq`) qisqa yo'l sifatida ishlayveradi. Profil uchun botga Telegram'da profilni tahrirlash ruxsati kerak. Ish vaqti `USAGE_UTC_OFFSET_HOURS` bo'yicha.
- **Tariflar:** Start (75 ⭐), Pro (`PREMIUM_STARS`, standart 150 ⭐), Business (400 ⭐). Narxlarni admin paneldan o'zgartirish mumkin.
- **Guruhlar (Premium):** botni guruhga qo'shing. "Har bir xabar" rejimi uchun uni admin qiling. Moderatsiya: so'kinish, havola, flood, kirish-chiqish xabarlarini tozalash, tungi rejim, kunlik post.
- **Bepul:** `/chat` (AI suhbat, kuniga 5 ta), `/quiz` (kunlik savol, ball), `/score`, `/kurs` (Markaziy bank kursi).
- **Limitlar (kuniga javob):** bepul 30, Start 150, Pro 500, Business 2000. Mijoz bir soatda 10 tadan ko'p AI javob olmaydi.

## O'rnatish
1. @BotFather → /mybots → bot → Bot Settings → Business Mode (yoki Secretary Mode) → yoqing.
2. `.env.example` dagi o'zgaruvchilarni to'ldiring. Majburiysi: `TELEGRAM_BOT_TOKEN`.
3. Ishga tushirish: `cd backend && pip install -r requirements-bot.txt && python -m app.bot.run`.
4. Deploy (Railway): [docs/deploy.md](docs/deploy.md).

## Cheklovlar
- Haqiqiy Telegram Business ulanishi va Stars to'lovi bilan to'liq sinalmagan.
- Premium avtomatik uzaymaydi. Admin `/refund <id>` oxirgi Stars to'lovini qaytaradi va Premiumni olib tashlaydi.
- Mijoz xabarlari tanlangan AI xizmatiga yuboriladi. Javobda egasi matnida yo'q narx, telefon yoki vaqt bo'lsa, javob yuborilmaydi va egasiga uzatiladi.
- Ma'lumot standart holatda JSON fayllarda saqlanadi (`DATA_FILE`, `assistant.json`). SQL talab qilinmaydi. Ixtiyoriy: `DATABASE_FILE` ni yozsangiz, ma'lumot SQLite bazaga o'tadi va JSON fayllar o'zgarishsiz qoladi. Bitta replica ishlating. Bir `DATA_FILE` ni ikkinchi jarayon ishlatsa, u ishga tushmaydi (`DATA_FILE.lock` qulfi; Windows'da bu tekshiruv yo'q).

## Mini App
Telegram ichida ochiladigan panel: zumrad rangli "liquid glass" dizayn, standart qorong'i mavzu, yorug' mavzu tugma bilan yoqiladi. Bot bilan bir jarayonda ishlaydi va bir xil ma'lumotni o'qiydi. Beshta bo'lim:
- **Bugun:** sizni nima kutayotgani, 7 kunlik javoblar, sozlash ro'yxati, javob rejimi, 1/3/8 soatlik pauza, tejalgan vaqt va keyingi marra.
- **Xabarlar:** bot tayyorlagan javoblarni tasdiqlash; kutayotgan mijozga ilovadan javob yozish, tayyor javobni bir bosishda qo'yish, javobni bilim bazasiga eslab qolish.
- **Mijozlar:** barcha yozganlar, qidiruv, oxirgi yozishma, shaxsiy eslatma, chatda botni 24 soatga jim qilish.
- **Bilim:** biznes ma'lumoti, shablonlar, takrorlanuvchi savollar, tayyor javoblar (qo'shish pullik tarifda).
- **Yana:** javobni sinash, tarif (limitlar, sotib olish, sinov muddati, promokod), statistika, ish vaqti, guruhlar, kunlik post, tariflar.
- **Yangi yil bezaklari** (1-dekabr – 14-yanvar, o'zi yoqiladi va o'chadi): qor, girlyanda, archalar, sanoq, salyut va o'yinda qishki ko'rinish. Yuqoridagi 🎄 tugmasi bilan o'chirish mumkin.
- Menyuda 📱 Mini App tugmasi: `.env` ga `MINIAPP_URL=https://<domen>/` yozing (faqat HTTPS). Bo'lmasa tugma chiqmaydi.
- Yoqish: `.env` ga `MINIAPP_PORT=8080` yozing (`MINIAPP_HOST` standart `0.0.0.0`). Server o'zi HTTPS qilmaydi: uni faqat HTTPS domen (reverse proxy yoki Railway domeni) orqali tashqariga chiqaring, portni to'g'ridan-to'g'ri ochiq qoldirmang.
- Admin panel (tugmalar): 🟢 Faol foydalanuvchilar (so'nggi 7 kun), sahifalangan foydalanuvchilar ro'yxati (oxirgi faollik bo'yicha), har bir foydalanuvchi kartasida oxirgi faollik, statistikada faollar soni.
- Qaytish uchun: har dushanba haftalik xulosa (javoblar, javob ulushi, tejalgan vaqt, ko'p so'ralgan savollar). Takroriy (3 marta) javobsiz savol uchun bilim bazasiga javob qo'shish taklifi. 48 soatdan beri narx so'ragan mijoz uchun follow-up matni taklifi (yuborilmaydi, egasi nusxalaydi).
- Bilim bo'limida tugma orqali tayyor shablonlar: kurs, salon, do'kon, klinika (faqat bo'sh bazada).
- Inline javoblar: istalgan chatda `@bot_nomi kalit` deb yozib, o'zingizning tayyor javoblaringizni qo'yish. BotFather'da `/setinline` ni yoqing.
- Guruh panelida tugma: tez-tez so'raladigan savollar ro'yxatini guruhga joylaydi.
- Bot har bir mijoz xabarini o'qiydi va saqlaydi, hatto javob bermasa ham. Ovozli xabar, stiker yoki javob bera olmagan savol egasiga "ga o'zingiz javob bering" deb yuboriladi va savollar navbatida turadi. Egasi o'zi yoqqan holatlar (bot o'chiq, egasi suhbatni o'zi olgan, ish vaqti) jim qoladi, lekin xabar tarixda saqlanadi.
- Mini App so'rovlari bot bilan bir xil ma'lumotni o'zgartiradi, shuning uchun ular bot event loop'ida bajariladi (parallel yozish yo'q).
- @BotFather → Bot Settings → Menu Button → Web App URL: `https://<domen>/`.
- Har bir so'rov Telegram initData imzosi bilan tekshiriladi. Boshqa eganing ma'lumotiga kirish 404 qaytaradi.
- To'lov faqat botda: Mini App tarifni sotmaydi, «Botda sotib olish» tugmasi botdagi Tariflar bo'limiga olib boradi. Do'st taklif qilish havolasi (Mini App → Tariflar) orqali do'st birinchi to'lov qilsa, taklif qilgan egaga kun qo'shiladi. Ilovadan yuborilgan javob Telegram'ga yetib bormasa, bot egasiga matni bilan xabar beradi.

## Testlar
`cd backend && pip install -r requirements-dev.txt && pytest`
