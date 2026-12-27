# Deploy (Railway)

Repozitoriyaning ildizidagi `Dockerfile` botni quradi va ishga tushiradi (`python -m app.bot.run`).

1. Railway'da loyihani GitHub repozitoriyasiga ulang. Root Directory bo'sh qolsin.
2. Variables bo'limiga `.env.example` dagi o'zgaruvchilarni kiriting. `TELEGRAM_BOT_TOKEN` va `APP_ENV=production` majburiy.
3. Servisga Volume ulang, mount path: `/app/data`. `DATA_FILE=/app/data/store.json` qiling. Sozlamalar, Premium va to'lovlar shu yerda saqlanadi.
   Railway Volume `root` nomidan ulanadi, konteyner esa oddiy foydalanuvchi bilan ishlaydi. Shuning uchun Variables ga `RAILWAY_RUN_UID=0` qo'shing, aks holda bot `/app/data` ga yoza olmaydi. Konteyner volume egasini o'zgartirib, keyin `root` huquqidan voz kechadi.
4. Bitta replica ishlating: Telegram bitta polling iste'molchisini qabul qiladi.
5. Qayta ishga tushirishda bot SIGTERM oladi va ma'lumotni saqlaydi.

Mahalliy ishga tushirish: `cd backend && pip install -r requirements-bot.txt && python -m app.bot.run`.
Testlar: `cd backend && pip install -r requirements-dev.txt && pytest`.
