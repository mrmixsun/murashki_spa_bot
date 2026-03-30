# Telegram-бот: long polling, SQLite, планировщик в процессе
FROM python:3.11-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Часовые пояса (для TZ в .env / переменных окружения)
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY marina_bot/ ./marina_bot/

# BOT_TOKEN, TZ, ALLOWED_USER_IDS и т.д. — задайте в панели justrunmy / переменных окружения
CMD ["python", "-m", "marina_bot"]
