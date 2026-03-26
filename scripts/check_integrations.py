import os
import smtplib
from pathlib import Path

import requests
from dotenv import load_dotenv

try:
    import google.generativeai as generativeai
except Exception:  # pragma: no cover - optional at runtime
    generativeai = None

try:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
except Exception:  # pragma: no cover - optional at runtime
    Credentials = None
    Request = None


def mask(value: str | None) -> str:
    if not value:
        return "[missing]"
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:4]}...{value[-4:]}"


def print_result(name: str, ok: bool, detail: str) -> None:
    status = "OK" if ok else "FAIL"
    print(f"[{status}] {name}: {detail}")


def check_required_env() -> bool:
    required = [
        "GEMINI_API_KEY",
        "GEMINI_MODEL",
        "SMS_WEBHOOK_TOKEN",
        "TWILIO_ACCOUNT_SID",
        "TWILIO_AUTH_TOKEN",
        "TWILIO_NUMBER",
        "HUBSPOT_API_KEY",
        "EMAIL_HOST",
        "EMAIL_PORT",
        "EMAIL_USER",
        "EMAIL_PASS",
        "EMAIL_FROM",
        "ADMIN_EMAIL",
        "GOOGLE_CALENDAR_TOKEN_PATH",
    ]
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        print_result("Environment", False, "Missing: " + ", ".join(missing))
        return False
    print_result("Environment", True, "All required env vars are populated.")
    return True


def check_gemini() -> bool:
    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    if not api_key:
        print_result("Gemini", False, "GEMINI_API_KEY is missing.")
        return False
    if generativeai is None:
        print_result("Gemini", False, "google.generativeai is not installed.")
        return False
    try:
        generativeai.configure(api_key=api_key)
        response = generativeai.GenerativeModel(model).generate_content(
            "Reply exactly OK"
        )
        text = getattr(response, "text", "").strip()
        print_result("Gemini", text == "OK", f"Model {model} responded with {text!r}.")
        return text == "OK"
    except Exception as exc:  # pragma: no cover - network dependent
        print_result("Gemini", False, f"{type(exc).__name__}: {exc}")
        return False


def check_hubspot() -> bool:
    api_key = os.getenv("HUBSPOT_API_KEY")
    if not api_key:
        print_result("HubSpot", False, "HUBSPOT_API_KEY is missing.")
        return False
    try:
        response = requests.get(
            "https://api.hubapi.com/integrations/v1/me",
            params={"hapikey": api_key},
            timeout=10,
        )
        ok = response.status_code == 200
        detail = f"status={response.status_code}"
        if ok:
            account = response.json().get("portalId")
            detail += f", portalId={account}"
        else:
            detail += f", body={response.text[:160]}"
        print_result("HubSpot", ok, detail)
        return ok
    except requests.RequestException as exc:  # pragma: no cover - network dependent
        print_result("HubSpot", False, f"{type(exc).__name__}: {exc}")
        return False


def check_email() -> bool:
    host = os.getenv("EMAIL_HOST")
    port = int(os.getenv("EMAIL_PORT", "587"))
    user = os.getenv("EMAIL_USER")
    password = os.getenv("EMAIL_PASS")
    if not all([host, user, password]):
        print_result("Email", False, "SMTP credentials are incomplete.")
        return False
    try:
        with smtplib.SMTP(host, port, timeout=15) as server:
            server.starttls()
            server.login(user, password)
        print_result("Email", True, f"Authenticated to {host}:{port} as {mask(user)}.")
        return True
    except Exception as exc:  # pragma: no cover - network dependent
        print_result("Email", False, f"{type(exc).__name__}: {exc}")
        return False


def check_calendar() -> bool:
    token_path = os.getenv("GOOGLE_CALENDAR_TOKEN_PATH", "token.json")
    path = Path(token_path)
    if Credentials is None or Request is None:
        print_result("Calendar", False, "Google auth dependencies are unavailable.")
        return False
    if not path.exists():
        print_result("Calendar", False, f"Token file not found at {path}.")
        return False
    try:
        creds = Credentials.from_authorized_user_file(
            str(path), ["https://www.googleapis.com/auth/calendar"]
        )
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        ok = bool(creds and creds.valid)
        detail = f"token_path={path}"
        print_result("Calendar", ok, detail if ok else detail + ", token invalid or expired.")
        return ok
    except Exception as exc:  # pragma: no cover - network dependent
        print_result("Calendar", False, f"{type(exc).__name__}: {exc}")
        return False


def main() -> int:
    load_dotenv()
    print("AileadBooking integration readiness")
    print("-" * 40)
    checks = [
        check_required_env(),
        check_gemini(),
        check_hubspot(),
        check_email(),
        check_calendar(),
    ]
    if all(checks):
        print("-" * 40)
        print("All integration checks passed.")
        return 0
    print("-" * 40)
    print("One or more integration checks failed.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
