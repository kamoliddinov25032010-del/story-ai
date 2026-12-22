# Deploying (Railway + Supabase)

These steps are untested: no deployment has been performed or verified.

## 1. Supabase
1. Create a project. In the SQL editor run, in order: `0001_init.sql`, `0002_consume_usage.sql`, `0003_storage.sql`, `0004_admin_stats.sql`. Fix any error before continuing.
2. Copy the project URL and the **service_role** key (server side only, never in the frontend).

## 2. Telegram
Create the bot with @BotFather and copy the token.

## 3. Railway (root directory `backend/`)
The Docker image starts the bot by default. Run exactly ONE instance. Set the variables from `.env.example`.
Without Supabase, attach a volume at `/app/data`, otherwise data is lost on every deploy (if saving fails with a permission error on the volume, set `RAILWAY_RUN_UID=0`).

The API is only needed for a future Mini App: add a second service with start command
`sh -c "uvicorn app.main:create_app --factory --host 0.0.0.0 --port $PORT"`, health check `/health`, plus `SESSION_SECRET`, `ALLOWED_ORIGINS` and Supabase.

## 4. Before real users
- Run `pytest -rs` with all requirements installed.
- Try every bot section once with real keys.
