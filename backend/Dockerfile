FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements-bot.txt .
RUN pip install --no-cache-dir -r requirements-bot.txt
COPY app ./app
RUN useradd --create-home appuser && mkdir /app/data && chown appuser /app/data
USER appuser
# The Telegram bot by default. The API image is built from requirements.txt with:
#   uvicorn app.main:create_app --factory --host 0.0.0.0 --port $PORT
CMD ["python", "-m", "app.bot.run"]
