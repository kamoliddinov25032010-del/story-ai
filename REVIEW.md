# Kod tekshiruvi: Story AI

Tekshirilgan commit: `16eee828d451a9ba5a30547a84e89d68c61ea086` (branch `main`).
Testlar: `cd backend && pytest` → 114 passed.

## Yaxshi tomonlari
- Mini App autentifikatsiyasi to'g'ri: Telegram initData HMAC-SHA256 bilan tekshiriladi, taqqoslash `compare_digest` bilan, 24 soatlik muddat bor (`backend/app/miniapp/auth.py`).
- Ma'lumot egasi ajratilgan: API har bir so'rovni egasining ID bo'yicha filtrlaydi, boshqa eganing ma'lumoti 404 qaytaradi (`backend/app/miniapp/api.py`).
- Frontend `esc()` orqali chiqaradi (`backend/app/miniapp/static/app.js`).
- Sirlar kodda yo'q, `.env` `.gitignore` va `.dockerignore` da.
- Docker non-root foydalanuvchi bilan ishlaydi.
- AI prompt mijoz xabarini `<conversation>` tegi ichida begona ma'lumot sifatida beradi.
- Admin amallari har bosilganda admin ID bo'yicha qayta tekshiriladi.

## Muammolar

### 1. Parallel kirish (yuqori)
Mini App alohida thread'da, bot esa asyncio event loop'da ishlaydi. Ikkalasi bir xil `store` ma'lumotlarini o'zgartiradi. `MiniApi` faqat o'z so'rovlari orasida lock ishlatadi, bot handler'lari bu lock'ni olmaydi. Natija: "dictionary changed size during iteration" xatosi yoki yo'qolgan yozuvlar bo'lishi mumkin.
Tuzatish: bot va Mini App uchun umumiy lock, yoki Mini App so'rovlarini event loop orqali o'tkazish.

### 2. Ma'lumot bitta JSON faylda (o'rta)
`DATA_FILE` faqat bitta jarayon uchun. Hozir bot va Mini App bir jarayonda, shuning uchun muammo yo'q. Ikkinchi replica qo'shilsa ma'lumot buziladi. README buni ogohlantiradi.

### 3. Noto'g'ri plan standarti (past)
`backend/app/bot/handlers.py` dagi `on_paid` noma'lum plan kelsa `"pro"` deb hisoblaydi. `pre_checkout` buni oldindan to'sadi, xavf past.
Shuningdek `"plus"` va `"pro"` nomlari aralashgan: Mini App'da "Pro" ko'rinadi, `usage.py` limitlarida ikkalasi ham bor.

### 4. Mini App HTTP'da ochiq (o'rta)
`MINIAPP_HOST` standart `0.0.0.0`. README HTTPS domen orqali ulashni tavsiya qiladi, lekin server o'zi HTTPS qilmaydi. Reverse proxy (masalan, Caddy yoki Railway domeni) orqali ishlatish kerak.

### 5. Xato logida upstream javobi (past)
`backend/app/ai/providers.py` da provider xatosida javobning 200 belgisi log'ga tushadi. Ichki ma'lumot chiqib ketishi mumkin.

### 6. Eski izohlar (past)
`backend/app/bot/run.py` da Supabase va "YouTube key" haqida izohlar bor, lekin bu integratsiyalar kodda yo'q.

## Sinovdan o'tmagan qismlar
- Haqiqiy Telegram Business ulanishi va Stars to'lovi (README ham shuni aytadi). Pul va mijoz xabarlari shu yerda, shuning uchun eng muhim sinov shu.
- `OpenAICompatTextProvider` haqiqiy endpoint bilan sinalmagan (`providers.py` o'zi yozadi).

## Xulosa
Auth, ma'lumot izolyatsiyasi va sirlarni boshqarish yaxshi. Production'dan oldin: 1-chi muammoni tuzatish va Business/Stars oqimini haqiqiy akkauntda sinash.

## Tuzatish holati
1. Parallel kirish: tuzatildi. Mini App so'rovlari endi bot event loop'ida bajariladi (`backend/app/bot/run.py`, `backend/app/miniapp/api.py`).
2. Bitta DATA_FILE, ikki jarayon: tuzatildi. Ikkinchi jarayon `DATA_FILE.lock` qulfi tufayli ishga tushmaydi (`backend/app/singleton.py`). Windows'da tekshiruv yo'q.
3. Noto'g'ri plan: "plus"/"pro" nomlari ataylab shunday (`plans.py` izohida tushuntirilgan). Noma'lum to'langan plan endi xato sifatida logga yoziladi (`handlers.py`).
4. Mini App HTTP: README'ga HTTPS reverse proxy talabi qo'shildi.
5. Provider xatosi: javob tanasi log'ga yozilmaydi, faqat HTTP status (`backend/app/ai/providers.py`).
6. Eski izohlar (Supabase, YouTube): olib tashlandi.

Testlar: 116 passed (2 ta yangi regressiya testi qo'shildi: `backend/tests/test_review_fixes.py`).
