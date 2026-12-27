# Used when Railway builds from the repository root (no Root Directory set). Runs the Telegram bot.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/requirements-bot.txt .
RUN pip install --no-cache-dir -r requirements-bot.txt
COPY backend/app ./app
RUN useradd --create-home appuser && mkdir /app/data && chown appuser /app/data
USER appuser
# If the platform starts the container as root (Railway with RAILWAY_RUN_UID=0, needed for its volume),
# hand the volume to appuser and drop root before the bot starts.
CMD ["sh", "-c", "if [ \"$(id -u)\" = 0 ]; then chown -R appuser /app/data && exec setpriv --reuid=appuser --regid=appuser --init-groups python -m app.bot.run; fi; exec python -m app.bot.run"]
