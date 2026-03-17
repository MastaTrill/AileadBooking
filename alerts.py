import requests
import os
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("TELEGRAM_ALERT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_ADMIN_ID")


def send_alert(message):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": f"🚨 BOT ALERT: {message}",
        "parse_mode": "Markdown",
    }
    try:
        requests.post(url, data=payload, timeout=10)
    except requests.RequestException as e:
        print(f"Failed to send Telegram alert: {e}")
