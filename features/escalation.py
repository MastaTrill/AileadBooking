# Human escalation alerts module (stub)

URGENT_KEYWORDS = ["emergency", "urgent", "asap", "immediately", "leak", "now"]


def is_urgent(text):
    return any(word in text.lower() for word in URGENT_KEYWORDS)


import os
import requests
from dotenv import load_dotenv

load_dotenv()


def notify_owner(lead_info):
    token = os.getenv("TELEGRAM_ALERT_TOKEN")
    chat_id = os.getenv("TELEGRAM_ADMIN_ID")
    admin_email = os.getenv("ADMIN_EMAIL")
    msg = f"🚨 URGENT LEAD: {lead_info}"
    # Telegram alert
    if token and chat_id:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = {"chat_id": chat_id, "text": msg}
        try:
            requests.post(url, data=payload, timeout=10)
        except requests.RequestException:
            pass
    # Email alert
    EMAIL_USER = os.getenv("EMAIL_USER")
    EMAIL_PASS = os.getenv("EMAIL_PASS")
    EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.example.com")
    EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
    if admin_email and EMAIL_USER and EMAIL_PASS:
        try:
            import smtplib
            from email.mime.text import MIMEText

            msg_obj = MIMEText(msg)
            msg_obj["Subject"] = "AileadBooking URGENT LEAD ALERT"
            msg_obj["From"] = EMAIL_USER
            msg_obj["To"] = admin_email
            with smtplib.SMTP(EMAIL_HOST, EMAIL_PORT) as server:
                server.starttls()
                server.login(EMAIL_USER, EMAIL_PASS)
                server.sendmail(EMAIL_USER, [admin_email], msg_obj.as_string())
        except Exception as e:
            print(f"[Escalation] Email send error: {e}")
