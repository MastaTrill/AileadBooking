import os
import json
from datetime import datetime, timedelta

from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPES = ["https://www.googleapis.com/auth/calendar"]


def get_calendar_service():
    token_path = os.getenv("GOOGLE_CALENDAR_TOKEN_PATH", "token.json")
    creds = None

    if os.path.exists(token_path):
        try:
            creds = Credentials.from_authorized_user_file(token_path, SCOPES)
        except Exception:
            creds = None

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except Exception:
            creds = None

    if creds and creds.valid:
        try:
            return build("calendar", "v3", credentials=creds)
        except Exception:
            pass

    return None


def get_auth_url():
    client_secret_path = os.getenv("GOOGLE_CLIENT_SECRET", "client_secret.json")

    if not os.path.exists(client_secret_path):
        return None

    try:
        from google_auth_oauthlib.flow import Flow

        flow = Flow.from_client_secrets_file(
            client_secret_path,
            scopes=SCOPES,
            redirect_uri="http://localhost:8080/calendar/callback",
        )

        auth_url, _ = flow.authorization_url(access_type="offline", prompt="consent")

        return {"auth_url": auth_url, "port": 8080}
    except Exception as e:
        print(f"Calendar auth error: {e}")
        return None

    try:
        from google_auth_oauthlib.flow import Flow

        flow = Flow.from_client_secrets_file(
            client_secret_path,
            scopes=SCOPES,
            redirect_uri="http://127.0.0.1:8888/callback",
        )

        auth_url, _ = flow.authorization_url(access_type="offline", prompt="consent")

        return {"auth_url": auth_url, "port": 8888}
    except Exception as e:
        print(f"Calendar auth error: {e}")
        return None


def check_conflict(start_time, end_time):
    service = get_calendar_service()
    if not service:
        return False
    try:
        if hasattr(service, "events"):
            events_result = (
                service.events()
                .list(
                    calendarId="primary",
                    timeMin=start_time,
                    timeMax=end_time,
                    singleEvents=True,
                    orderBy="startTime",
                )
                .execute()
            )
            events = events_result.get("items", [])
            return len(events) > 0
    except HttpError:
        pass
    return False


def reschedule_event(event_id, new_start_time, duration_minutes=30):
    service = get_calendar_service()
    if not service:
        return False
    try:
        if hasattr(service, "events"):
            event = (
                service.events().get(calendarId="primary", eventId=event_id).execute()
            )
            start_dt = datetime.fromisoformat(new_start_time.replace("Z", "+00:00"))
            end_dt = start_dt + timedelta(minutes=duration_minutes)
            event["start"]["dateTime"] = new_start_time
            event["end"]["dateTime"] = end_dt.isoformat()
            updated = (
                service.events()
                .update(calendarId="primary", eventId=event_id, body=event)
                .execute()
            )
            return updated
    except HttpError:
        pass
    return False


def cancel_event(event_id):
    service = get_calendar_service()
    if not service:
        return False
    try:
        if hasattr(service, "events"):
            service.events().delete(calendarId="primary", eventId=event_id).execute()
            return True
    except HttpError:
        pass
    return False
