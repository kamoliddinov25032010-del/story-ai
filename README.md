# Story AI

Telegram bot (AI g'oyalar, matn, rasm, video qidirish). Mini App shart emas: hammasi chatda ishlaydi.

## Ishga tushirish (Python 3.11+)
1. `.env.example` faylini `.env` deb nusxalang.
2. `TELEGRAM_BOT_TOKEN` (@BotFather) va `TEXT_PROVIDER_API_KEY` (https://aistudio.google.com) ni yozing.
3. Terminalda:
```
cd backend
python -m venv .venv
.venv\Scripts\activate        # Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
python -m app.bot.run
```
Rasm uchun `IMAGE_PROVIDER_*` (pullik), video qidirish uchun `YOUTUBE_API_KEY` ni to'ldiring. Bo'sh qolsa, shu bo'lim "sozlanmagan" deb javob beradi.
Ma'lumotlar `backend/data/store.json` faylida saqlanadi (Supabase ixtiyoriy). Botdan faqat BITTA nusxa ishlating.

Quyida texnik ma'lumot (inglizcha).

## What exists
| Area | Status |
|---|---|
| Telegram login (initData HMAC), signed sessions, rate limiting, safe errors | built, unit-tested |
| Story Ideas, Text AI (uz/ru/en, 10 styles, provider fallback, JSON validation) | built, unit-tested |
| Image AI (async jobs, retries, timeout, private storage, refund on failure) | built, unit-tested |
| Video Finder (YouTube adapter, cache, original-source links with attribution, saved links) | built, unit-tested |
| Plans + quotas (Free/Pro/Business, expiry, atomic daily limits) | built, unit-tested |
| History (list/delete own results) | built |
| Telegram bot (all generation in chat, 3 languages) | chat flows unit-tested; aiogram layer **not run against real Telegram** |
| Admin API (stats, failed jobs, ban/unban, audit log) | built, logic tested |
| Database schema, RLS, atomic quota + stats functions (4 migrations) | written, **not applied** |
| Docker + Railway config | written, **not deployed** |
| **Not built** | Mini App (React), payments + payment verification, Reel Maker (FFmpeg), AI Video Creator, voiceover, admin web UI, announcements, provider-config UI |

## Layout
- `backend/app/` API, services, bot (`app/bot/`), security, repositories
- `backend/tests/` unit and API tests
- `supabase/migrations/` SQL, run in order 0001 to 0004
- `docs/deploy.md` deployment steps; `.env.example` every variable

## API (all need `Authorization: Bearer <token>` except health/login)
`GET /health` · `POST /auth/telegram` · `GET /me` · `PATCH /me/language` · `GET /usage` ·
`POST /ideas` · `POST /text` · `GET /history` · `DELETE /history/{id}` ·
`POST /images` (202, returns job) · `GET /jobs/{id}` ·
`POST /videos/search` · `POST|GET /videos/saved` · `DELETE /videos/saved/{id}` ·
`GET /admin/stats` · `GET /admin/failed-jobs` · `POST /admin/users/{telegram_id}/ban` (admins only, decided server-side)

## Run the tests
```
cd backend
pip install -r requirements-dev.txt
pytest -rs
```
Last run: 125 passed, 1 skipped (`tests/test_api.py` needs FastAPI/httpx, which were not available).

## API (only for a future Mini App)
`uvicorn app.main:create_app --factory --reload` (needs `SESSION_SECRET`). Without Supabase the API and the bot do not share data.

## Known limitations
- Never exercised against live services: Supabase, Telegram, the OpenAI-compatible text/image adapters, YouTube. Only stubbed HTTP in tests. The SQL has not been run on a real Postgres.
- Plan limits are defined in `app/usage.py` and duplicated in the 0001 seed rows; keep in sync. Daily quotas reset at local midnight (`USAGE_UTC_OFFSET_HOURS`).
- Image jobs run as in-process tasks; a restart mid-job leaves the job `running`. Rate limiting is in-memory (single instance). Both need Redis before scaling out.
- Saved links are capped at 100 per user (constant); plan-based saved-content limits and history retention are not enforced yet.
- AI cost is recorded for images (flat configurable value) but not for text/ideas (token counts are only logged).
- Prices (29 900 / 79 900 UZS) are proposed test prices and configurable; no payment provider is integrated, so nobody can be upgraded yet.
- Video Finder returns links only. It never downloads or re-hosts third-party videos.
