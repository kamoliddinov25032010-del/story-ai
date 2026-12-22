# Used when Railway builds from the repository root (no Root Directory set). Runs the Telegram bot.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/requirements-bot.txt .
RUN pip install --no-cache-dir -r requirements-bot.txt
COPY backend/app ./app
RUN useradd --create-home appuser && mkdir /app/data && chown appuser /app/data
USER appuser
CMD ["python", "-m", "app.bot.run"]
