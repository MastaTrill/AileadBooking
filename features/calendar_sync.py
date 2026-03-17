# type: ignore[reportAttributeAccessIssue]
# Google Calendar two-way sync module
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.errors import HttpError
import os
from datetime import datetime, timedelta

SCOPES = ["https://www.googleapis.com/auth/calendar"]


def get_calendar_service():
    creds = None
    token_path = os.getenv("GOOGLE_CALENDAR_TOKEN_PATH", "token.json")

    # Load existing token
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)

    # Refresh token if expired
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())

    # If still no valid creds, return None
    if not creds or not creds.valid:
        return None

    return build("calendar", "v3", credentials=creds)


def check_conflict(start_time, end_time):
    """
    start_time and end_time must be RFC3339 strings, e.g.:
    "2025-03-10T10:00:00-06:00"
    """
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
        else:
            print("[Calendar Sync] Service has no 'events' attribute.")
            return False
    except HttpError as e:
        print(f"[Calendar Sync] Google API error checking conflict: {e}")
        return False


def reschedule_event(event_id, new_start_time, duration_minutes=30):
    """
    new_start_time must be RFC3339 string.
    Duration defaults to 30 minutes.
    """
    service = get_calendar_service()
    if not service:
        return False
    try:
        if hasattr(service, "events"):
            event = (
                service.events().get(calendarId="primary", eventId=event_id).execute()
            )
            # Compute new end time
            start_dt = datetime.fromisoformat(new_start_time.replace("Z", "+00:00"))
            end_dt = start_dt + timedelta(minutes=duration_minutes)
            event["start"]["dateTime"] = new_start_time
            event["end"]["dateTime"] = end_dt.isoformat()
            updated_event = (
                service.events()
                .update(calendarId="primary", eventId=event_id, body=event)
                .execute()
            )
            return updated_event
        else:
            print("[Calendar Sync] Service has no 'events' attribute.")
            return False
    except HttpError as e:
        print(f"[Calendar Sync] Google API error rescheduling event: {e}")
        return False


def cancel_event(event_id):
    service = get_calendar_service()
    if not service:
        return False
    try:
        if hasattr(service, "events"):
            service.events().delete(calendarId="primary", eventId=event_id).execute()
            return True
        else:
            print("[Calendar Sync] Service has no 'events' attribute.")
            return False
    except HttpError as e:
        print(f"[Calendar Sync] Google API error cancelling event: {e}")
        return False
