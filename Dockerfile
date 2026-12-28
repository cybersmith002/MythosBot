FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY mythos_discord_bot.py .
COPY bot_config.example.json .

CMD ["python", "mythos_discord_bot.py"]
