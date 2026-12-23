import logging
import os
import secrets
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, Form, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from alerts import send_alert
from email_utils import send_email
from features import calendar_sync, crm
from features.admin_panel import export_leads_csv, filter_leads
from features.analytics import get_booking_stats
from features.escalation import is_urgent, notify_owner
from features.followup import schedule_followup
from features.multiclient import (
    authenticate_user,
    create_user,
    get_client_data,
    hash_password,
    reset_user_password,
    validate_password,
    validate_username,
)
from features.webchat import handle_webchat_message
from features.voice import handle_voice_call

load_dotenv()

logging.basicConfig(
    filename="audit.log", level=logging.INFO, format="%(asctime)s %(message)s"
)

app = FastAPI()
templates = Jinja2Templates(directory="templates")

AUDIT_LOG_PATH = Path("audit.log")
DB_PATH = os.getenv("DATABASE_PATH", "leads.db")
SESSION_TIMEOUT = timedelta(minutes=30)
SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
SESSION_COOKIE_SAMESITE = os.getenv("SESSION_COOKIE_SAMESITE", "lax")
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]

if ALLOWED_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


class RegisterRequest(BaseModel):
    username: str
    password: str
    client_id: int
    email: str | None = None
    role: Literal["admin", "agent", "client"] = "client"


class LoginRequest(BaseModel):
    username: str
    password: str


class PasswordResetRequest(BaseModel):
    username: str
    new_password: str
    email: str | None = None


class ProfileUpdateRequest(BaseModel):
    new_password: str | None = None
    email: str | None = None


class LeadUpdateRequest(BaseModel):
    name: str | None = None
    phone: str | None = None
    zip: str | None = None
    status: str | None = None
    last_msg: str | None = None
    ai_notes: str | None = None


class LeadNoteRequest(BaseModel):
    note: str = Field(min_length=1, max_length=2000)


class LeadTagRequest(BaseModel):
    tags: list[str] = Field(default_factory=list)


class CalendarBookRequest(BaseModel):
    start_time: str
    duration_minutes: int = Field(default=30, ge=15, le=240)
    lead_id: int | None = None
    title: str = "Roofing Appointment"
    description: str | None = None
    timezone: str | None = None


class CalendarRescheduleRequest(BaseModel):
    appointment_id: int
    new_start_time: str
    duration_minutes: int = Field(default=30, ge=15, le=240)


class CalendarCancelRequest(BaseModel):
    appointment_id: int


class CrmSyncManualRequest(BaseModel):
    name: str | None = None
    phone: str | None = None
    zip: str | None = None
    status: str | None = None
    ai_notes: str | None = None


class WebchatSessionCreateRequest(BaseModel):
    client_id: int
    user_id: str = "web"


class WebchatMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: str | None = None
    client_id: int | None = None
    user_id: str = "web"


class FollowupUpdateRequest(BaseModel):
    message: str | None = None
    due_time: str | None = None
    sent: bool | None = None


class VoiceCallRequest(BaseModel):
    audio: str  # base64 encoded
    format: str = "wav"


class AdminLeadFilterRequest(BaseModel):
    status: str | None = None
    phone: str | None = None
    zip: str | None = None


def utc_now() -> datetime:
    return datetime.now(UTC)


def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_column(
    cursor: sqlite3.Cursor, table_name: str, column_name: str, definition: str
) -> None:
    cursor.execute(f"PRAGMA table_info({table_name})")
    existing = {row[1] for row in cursor.fetchall()}
    if column_name not in existing:
        cursor.execute(
            f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}"
        )


def init_db() -> None:
    db_parent = Path(DB_PATH).parent
    if str(db_parent) not in ("", "."):
        db_parent.mkdir(parents=True, exist_ok=True)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        username TEXT UNIQUE,
        password TEXT,
        client_id INTEGER,
        email TEXT,
        role TEXT DEFAULT 'client'
    )"""
    )
    cursor.execute(
        """CREATE TABLE IF NOT EXISTS leads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        phone TEXT,
        zip TEXT,
        status TEXT,
        last_msg TEXT,
        ai_notes TEXT,
        client_id INTEGER
    )"""
    )
    cursor.execute(
        """CREATE TABLE IF NOT EXISTS followups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        lead_id INTEGER,
        message TEXT,
        due_time TEXT,
        sent INTEGER DEFAULT 0
    )"""
    )
    cursor.execute(
        """CREATE TABLE IF NOT EXISTS sessions (
        session_id TEXT PRIMARY KEY,
        username TEXT NOT NULL,
        client_id INTEGER NOT NULL,
        role TEXT NOT NULL,
        created_at TEXT NOT NULL,
        last_active TEXT NOT NULL
    )"""
    )
    cursor.execute(
        """CREATE TABLE IF NOT EXISTS lead_notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        lead_id INTEGER NOT NULL,
        note TEXT NOT NULL,
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL
    )"""
    )
    cursor.execute(
        """CREATE TABLE IF NOT EXISTS lead_tags (
        lead_id INTEGER NOT NULL,
        tag TEXT NOT NULL,
        UNIQUE(lead_id, tag)
    )"""
    )
    cursor.execute(
        """CREATE TABLE IF NOT EXISTS appointments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        lead_id INTEGER,
        client_id INTEGER NOT NULL,
        event_id TEXT,
        title TEXT NOT NULL,
        description TEXT,
        start_time TEXT NOT NULL,
        end_time TEXT NOT NULL,
        timezone TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'scheduled'
    )"""
    )
    cursor.execute(
        """CREATE TABLE IF NOT EXISTS webchat_sessions (
        session_id TEXT PRIMARY KEY,
        client_id INTEGER NOT NULL,
        user_id TEXT NOT NULL,
        created_at TEXT NOT NULL
    )"""
    )
    cursor.execute(
        """CREATE TABLE IF NOT EXISTS webchat_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        sender TEXT NOT NULL,
        message TEXT NOT NULL,
        created_at TEXT NOT NULL
    )"""
    )
    ensure_column(cursor, "users", "email", "TEXT")
    ensure_column(cursor, "users", "role", "TEXT DEFAULT 'client'")
    ensure_column(cursor, "leads", "client_id", "INTEGER")
    ensure_column(cursor, "leads", "ai_notes", "TEXT")
    conn.commit()
    conn.close()


init_db()


def get_tz_from_zip(zip_code: str | None) -> str:
    first_digit = str(zip_code)[0] if zip_code else ""
    tz_mapping = {
        "0": "America/Anchorage",
        "1": "America/New_York",
        "2": "America/New_York",
        "3": "America/Chicago",
        "4": "America/Denver",
        "5": "America/Los_Angeles",
        "6": "America/Denver",
        "7": "America/Los_Angeles",
        "8": "America/Chicago",
        "9": "America/Los_Angeles",
    }
    return tz_mapping.get(first_digit, "UTC")


def require_role(user: dict[str, Any], allowed_roles: list[str]) -> None:
    if user.get("role") not in allowed_roles:
        raise HTTPException(status_code=403, detail="Insufficient permissions.")


def create_session(username: str, client_id: int, role: str) -> str:
    session_id = secrets.token_hex(16)
    now = utc_now().isoformat()
    conn = get_db_connection()
    conn.execute(
        "INSERT INTO sessions "
        "(session_id, username, client_id, role, created_at, last_active) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (session_id, username, client_id, role, now, now),
    )
    conn.commit()
    conn.close()
    return session_id


def delete_session(session_id: str) -> None:
    conn = get_db_connection()
    conn.execute("DELETE FROM sessions WHERE session_id=?", (session_id,))
    conn.commit()
    conn.close()


def get_current_user(request: Request) -> dict[str, Any]:
    session_id = request.cookies.get("session_id")
    if not session_id:
        raise HTTPException(status_code=401, detail="Not authenticated")

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT session_id, username, client_id, role, last_active FROM sessions WHERE session_id=?",
        (session_id,),
    )
    session = cursor.fetchone()
    if not session:
        conn.close()
        raise HTTPException(status_code=401, detail="Not authenticated")

    last_active = datetime.fromisoformat(session["last_active"])
    now = utc_now()
    if now - last_active > SESSION_TIMEOUT:
        cursor.execute("DELETE FROM sessions WHERE session_id=?", (session_id,))
        conn.commit()
        conn.close()
        raise HTTPException(status_code=401, detail="Session expired")

    cursor.execute(
        "UPDATE sessions SET last_active=? WHERE session_id=?",
        (now.isoformat(), session_id),
    )
    cursor.execute(
        "SELECT username, client_id, role, email FROM users WHERE username=?",
        (session["username"],),
    )
    user_row = cursor.fetchone()
    conn.commit()
    conn.close()

    if not user_row:
        delete_session(session_id)
        raise HTTPException(status_code=401, detail="User not found")

    return {
        "username": user_row["username"],
        "client_id": user_row["client_id"],
        "role": user_row["role"],
        "email": user_row["email"],
    }


def fetch_lead_for_client(
    conn: sqlite3.Connection, client_id: int, lead_id: int
) -> sqlite3.Row:
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, name, phone, zip, status, last_msg, ai_notes, client_id FROM leads WHERE id=? AND client_id=?",
        (lead_id, client_id),
    )
    lead = cursor.fetchone()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    return lead


def get_lead_notes(conn: sqlite3.Connection, lead_id: int) -> list[dict[str, Any]]:
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, note, created_at, created_by FROM lead_notes WHERE lead_id=? ORDER BY id ASC",
        (lead_id,),
    )
    return [dict(row) for row in cursor.fetchall()]


def get_lead_tags(conn: sqlite3.Connection, lead_id: int) -> list[str]:
    cursor = conn.cursor()
    cursor.execute(
        "SELECT tag FROM lead_tags WHERE lead_id=? ORDER BY tag ASC",
        (lead_id,),
    )
    return [row["tag"] for row in cursor.fetchall()]


def serialize_lead(
    conn: sqlite3.Connection, lead: sqlite3.Row, include_related: bool = True
) -> dict[str, Any]:
    payload = {
        "id": lead["id"],
        "name": lead["name"],
        "phone": lead["phone"],
        "zip": lead["zip"],
        "status": lead["status"],
        "last_msg": lead["last_msg"],
        "ai_notes": lead["ai_notes"],
        "client_id": lead["client_id"],
    }
    if include_related:
        payload["notes"] = get_lead_notes(conn, lead["id"])
        payload["tags"] = get_lead_tags(conn, lead["id"])
    return payload


def parse_iso_datetime(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid datetime format.") from exc
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed


def create_calendar_event(
    title: str,
    description: str,
    start_time: datetime,
    duration_minutes: int,
    timezone_name: str,
) -> str | None:
    service = calendar_sync.get_calendar_service()
    if not service or not hasattr(service, "events"):
        return None

    end_time = start_time + timedelta(minutes=duration_minutes)
    event = {
        "summary": title,
        "description": description,
        "start": {"dateTime": start_time.isoformat(), "timeZone": timezone_name},
        "end": {"dateTime": end_time.isoformat(), "timeZone": timezone_name},
    }
    created = service.events().insert(calendarId="primary", body=event).execute()
    return created.get("id")


def tail_log_lines(limit: int) -> list[str]:
    if not AUDIT_LOG_PATH.exists():
        return []
    lines = AUDIT_LOG_PATH.read_text(encoding="utf-8", errors="ignore").splitlines()
    return lines[-limit:]


def process_inbound_message(
    *,
    client_id: int,
    from_number: str,
    body: str,
    actor: str,
    zip_code: str | None = None,
) -> dict[str, Any]:
    user_tz = get_tz_from_zip(zip_code or "75474")
    ai_msg = None
    lead_id = None
    appointment_id = None
    try:
        ai_msg = handle_webchat_message(actor, body)
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO leads (name, phone, zip, status, last_msg, ai_notes, client_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("", from_number, zip_code or "", "Qualified", body, body, client_id),
        )
        lead_id = cursor.lastrowid

        if ai_msg and "ACTION:BOOK" in ai_msg:
            parts = ai_msg.split("|")
            if len(parts) > 1:
                start_time = parse_iso_datetime(parts[1].strip())
                end_time = start_time + timedelta(minutes=30)
                if calendar_sync.check_conflict(
                    start_time.isoformat(), end_time.isoformat()
                ):
                    ai_msg = f"Sorry, there is a scheduling conflict at {start_time.isoformat()}."
                else:
                    event_id = create_calendar_event(
                        "Roofing Appointment",
                        f"Lead phone: {from_number}",
                        start_time,
                        30,
                        user_tz,
                    )
                    cursor.execute(
                        "INSERT INTO appointments "
                        "(lead_id, client_id, event_id, title, description, "
                        "start_time, end_time, timezone, status) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            lead_id,
                            client_id,
                            event_id,
                            "Roofing Appointment",
                            f"Lead phone: {from_number}",
                            start_time.isoformat(),
                            end_time.isoformat(),
                            user_tz,
                            "scheduled",
                        ),
                    )
                    appointment_id = cursor.lastrowid
                    ai_msg = f"Perfect! I've scheduled you for {start_time.isoformat()} ({user_tz})."

        crm.sync_lead_to_crm(
            {
                "name": "",
                "phone": from_number,
                "zip": zip_code or "",
                "status": "Qualified",
                "ai_notes": body,
            }
        )
        conn.commit()

        if not (ai_msg and "scheduled you for" in ai_msg):
            schedule_followup(
                lead_id,
                "Just checking in! Are you still interested in a quote?",
                delay_hours=24,
            )

        if is_urgent(body):
            notify_owner(f"From: {from_number}, Msg: {body}")

        conn.commit()
        conn.close()
    except HTTPException:
        raise
    except Exception as exc:
        send_alert(f"Message processing error: {exc}")
        ai_msg = "Sorry, there was an error processing your request."

    return {"reply": ai_msg, "lead_id": lead_id, "appointment_id": appointment_id}


@app.get("/")
@app.get("/index")
@app.get("/home")
async def index_page(request: Request):
    return templates.TemplateResponse(request, "index.html", {})


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "online"}


@app.get("/api")
def api_health() -> dict[str, str]:
    return {"status": "online"}


@app.get("/calendar/connect")
async def calendar_connect(request: Request):
    from features.calendar_sync import get_auth_url

    get_current_user(request)
    result = get_auth_url()
    if result and isinstance(result, dict):
        return result
    return {"message": "Setup required. See documentation."}


@app.get("/calendar/callback")
async def calendar_callback(code: str = None, error: str = None):
    if error:
        return {"message": f"Auth error: {error}"}

    if not code:
        return {"message": "No authorization code provided"}

    try:
        from google_auth_oauthlib.flow import Flow
        import os

        client_secret_path = os.getenv("GOOGLE_CLIENT_SECRET", "client_secret.json")
        flow = Flow.from_client_secrets_file(
            client_secret_path,
            scopes=["https://www.googleapis.com/auth/calendar"],
            redirect_uri="http://localhost:8080/calendar/callback",
        )
        flow.fetch_token(code=code)

        creds = flow.credentials
        token_path = os.getenv("GOOGLE_CALENDAR_TOKEN_PATH", "token.json")
        import json

        with open(token_path, "w") as f:
            json.dump(
                {
                    "token": creds.token,
                    "refresh_token": creds.refresh_token,
                    "token_uri": creds.token_uri,
                    "client_id": creds.client_id,
                    "client_secret": creds.client_secret,
                    "scopes": list(creds.scopes),
                },
                f,
            )

        return {"message": "Calendar connected successfully!", "success": True}
    except Exception as e:
        return {"message": f"Error: {str(e)}"}


@app.get("/calendar/status")
async def calendar_status(request: Request):
    from features.calendar_sync import get_calendar_service

    get_current_user(request)
    service = get_calendar_service()
    return {"connected": service is not None}


@app.get("/login")
async def login_page(request: Request):
    return templates.TemplateResponse(request, "login.html", {})


@app.get("/app")
async def frontend_page(request: Request):
    return templates.TemplateResponse(request, "frontend.html", {})


@app.get("/register")
async def register_page(request: Request):
    return templates.TemplateResponse(request, "register.html", {})


@app.get("/reset-password")
async def reset_password_page(request: Request):
    return templates.TemplateResponse(request, "reset-password.html", {})


@app.post("/register")
async def register(payload: RegisterRequest) -> dict[str, str]:
    if not validate_username(payload.username):
        raise HTTPException(
            status_code=400,
            detail="Invalid username. Use 3-32 letters, numbers, _ or -.",
        )
    if not validate_password(payload.password):
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 8 characters, include a letter and a number.",
        )

    try:
        create_user(payload.username, payload.password, payload.client_id, payload.role)
        if payload.email:
            send_email(
                payload.email,
                "Welcome to AileadBooking",
                f"Hello {payload.username}, your account has been created.",
            )
        logging.info(
            "User %s registered for client %s", payload.username, payload.client_id
        )
        return {"message": "Registration successful"}
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail=f"Registration failed: {exc}"
        ) from exc


@app.post("/login")
async def login(payload: LoginRequest) -> JSONResponse:
    if not validate_username(payload.username):
        raise HTTPException(status_code=400, detail="Invalid username format.")

    role = authenticate_user(payload.username, payload.password)
    if not role:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT client_id, email FROM users WHERE username=?", (payload.username,)
    )
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=401, detail="User not found")

    session_id = create_session(payload.username, row["client_id"], role)
    resp = JSONResponse(
        {
            "message": "Login successful",
            "role": role,
            "client_id": row["client_id"],
            "username": payload.username,
        }
    )
    resp.set_cookie(
        "session_id",
        session_id,
        httponly=True,
        samesite=SESSION_COOKIE_SAMESITE,
        secure=SESSION_COOKIE_SECURE,
    )
    return resp


@app.post("/logout")
async def logout(request: Request) -> JSONResponse:
    session_id = request.cookies.get("session_id")
    if session_id:
        delete_session(session_id)
    resp = JSONResponse({"message": "Logout successful"})
    resp.delete_cookie("session_id")
    return resp


@app.get("/me")
async def me(request: Request) -> dict[str, Any]:
    return get_current_user(request)


@app.post("/profile")
async def update_profile(
    payload: ProfileUpdateRequest, request: Request
) -> dict[str, str]:
    user = get_current_user(request)
    conn = get_db_connection()
    cursor = conn.cursor()

    if payload.new_password:
        if not validate_password(payload.new_password):
            conn.close()
            raise HTTPException(
                status_code=400,
                detail="Password must be at least 8 characters, include a letter and a number.",
            )
        cursor.execute(
            "UPDATE users SET password=? WHERE username=?",
            (hash_password(payload.new_password), user["username"]),
        )
        logging.info("User %s updated password.", user["username"])

    if payload.email:
        cursor.execute(
            "UPDATE users SET email=? WHERE username=?",
            (payload.email, user["username"]),
        )
        logging.info("User %s updated email to %s.", user["username"], payload.email)

    conn.commit()
    conn.close()
    return {"message": "Profile updated"}


@app.post("/reset-password")
async def reset_password(payload: PasswordResetRequest) -> dict[str, str]:
    try:
        reset_user_password(payload.username, payload.new_password)
        logging.info("Password reset for user %s.", payload.username)
        if payload.email:
            send_email(
                payload.email,
                "AileadBooking Password Reset",
                f"Hello {payload.username}, your password has been reset.",
            )
        return {"message": "Password reset successful"}
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail=f"Password reset failed: {exc}"
        ) from exc


@app.post("/admin/filter-leads")
async def filter_leads_api(
    payload: AdminLeadFilterRequest, request: Request
) -> dict[str, list[dict[str, Any]]]:
    user = get_current_user(request)
    require_role(user, ["admin"])
    criteria = payload.model_dump(exclude_none=True)
    criteria["client_id"] = user["client_id"]
    rows = filter_leads(criteria)
    leads = [
        {
            "id": row[0],
            "name": row[1],
            "phone": row[2],
            "zip": row[3],
            "status": row[4],
            "last_msg": row[5],
            "ai_notes": row[6],
        }
        for row in rows
    ]
    return {"leads": leads}


@app.get("/my-leads")
async def my_leads(request: Request) -> dict[str, Any]:
    user = get_current_user(request)
    return {"leads": get_client_data(user["client_id"])}


@app.get("/leads")
async def list_leads(
    request: Request,
    status: str | None = Query(default=None),
    zip_code: str | None = Query(default=None, alias="zip"),
    phone: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=25, ge=1, le=100),
) -> dict[str, Any]:
    user = get_current_user(request)
    offset = (page - 1) * limit
    conn = get_db_connection()
    cursor = conn.cursor()

    where = ["client_id=?"]
    params: list[Any] = [user["client_id"]]
    if status:
        where.append("status=?")
        params.append(status)
    if zip_code:
        where.append("zip=?")
        params.append(zip_code)
    if phone:
        where.append("phone LIKE ?")
        params.append(f"%{phone}%")

    where_clause = " AND ".join(where)
    # where_clause is assembled only from hardcoded column predicates.
    cursor.execute(
        f"SELECT COUNT(*) AS count FROM leads WHERE {where_clause}",  # nosec B608
        params,
    )
    total = cursor.fetchone()["count"]
    cursor.execute(
        "SELECT id, name, phone, zip, status, last_msg, ai_notes, client_id "
        f"FROM leads WHERE {where_clause} ORDER BY id DESC LIMIT ? OFFSET ?",  # nosec B608
        [*params, limit, offset],
    )
    leads = [serialize_lead(conn, row) for row in cursor.fetchall()]
    conn.close()
    return {"items": leads, "page": page, "limit": limit, "total": total}


@app.get("/leads/{lead_id}")
async def get_lead(lead_id: int, request: Request) -> dict[str, Any]:
    user = get_current_user(request)
    conn = get_db_connection()
    lead = fetch_lead_for_client(conn, user["client_id"], lead_id)
    payload = serialize_lead(conn, lead)
    conn.close()
    return payload


@app.patch("/leads/{lead_id}")
async def update_lead(
    lead_id: int, payload: LeadUpdateRequest, request: Request
) -> dict[str, Any]:
    user = get_current_user(request)
    updates = payload.model_dump(exclude_none=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No updates supplied.")

    conn = get_db_connection()
    fetch_lead_for_client(conn, user["client_id"], lead_id)
    assignments = ", ".join(f"{key}=?" for key in updates)
    conn.execute(
        f"UPDATE leads SET {assignments} WHERE id=? AND client_id=?",  # nosec B608
        [*updates.values(), lead_id, user["client_id"]],
    )
    conn.commit()
    lead = fetch_lead_for_client(conn, user["client_id"], lead_id)
    logging.info("User %s updated lead %s", user["username"], lead_id)
    response = serialize_lead(conn, lead)
    conn.close()
    return response


@app.post("/leads/{lead_id}/notes")
async def add_lead_note(
    lead_id: int, payload: LeadNoteRequest, request: Request
) -> dict[str, Any]:
    user = get_current_user(request)
    conn = get_db_connection()
    fetch_lead_for_client(conn, user["client_id"], lead_id)
    now = utc_now().isoformat()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO lead_notes (lead_id, note, created_at, created_by) VALUES (?, ?, ?, ?)",
        (lead_id, payload.note, now, user["username"]),
    )
    cursor.execute(
        "UPDATE leads SET ai_notes=? WHERE id=? AND client_id=?",
        (payload.note, lead_id, user["client_id"]),
    )
    conn.commit()
    logging.info("User %s added note to lead %s", user["username"], lead_id)
    note = {
        "id": cursor.lastrowid,
        "lead_id": lead_id,
        "note": payload.note,
        "created_at": now,
        "created_by": user["username"],
    }
    conn.close()
    return note


@app.get("/analytics/summary")
async def analytics_summary(request: Request) -> dict[str, Any]:
    user = get_current_user(request)
    return get_booking_stats(user["client_id"])


@app.get("/admin/leads/export")
async def export_leads(request: Request) -> StreamingResponse:
    user = get_current_user(request)
    require_role(user, ["admin"])
    csv_content = export_leads_csv(user["client_id"])
    headers = {"Content-Disposition": "attachment; filename=leads.csv"}
    return StreamingResponse(
        iter([csv_content]), media_type="text/csv", headers=headers
    )


@app.post("/admin/leads/{lead_id}/tags")
async def replace_lead_tags(
    lead_id: int, payload: LeadTagRequest, request: Request
) -> dict[str, Any]:
    user = get_current_user(request)
    require_role(user, ["admin"])
    normalized_tags = sorted({tag.strip() for tag in payload.tags if tag.strip()})
    conn = get_db_connection()
    fetch_lead_for_client(conn, user["client_id"], lead_id)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM lead_tags WHERE lead_id=?", (lead_id,))
    for tag in normalized_tags:
        cursor.execute(
            "INSERT OR IGNORE INTO lead_tags (lead_id, tag) VALUES (?, ?)",
            (lead_id, tag),
        )
    conn.commit()
    conn.close()
    logging.info("Admin %s updated tags on lead %s", user["username"], lead_id)
    return {"lead_id": lead_id, "tags": normalized_tags}


@app.get("/calendar/availability")
async def calendar_availability(
    request: Request,
    start_time: str = Query(...),
    duration_minutes: int = Query(default=30, ge=15, le=240),
) -> dict[str, Any]:
    get_current_user(request)
    start = parse_iso_datetime(start_time)
    end = start + timedelta(minutes=duration_minutes)
    has_conflict = calendar_sync.check_conflict(start.isoformat(), end.isoformat())
    return {
        "start_time": start.isoformat(),
        "end_time": end.isoformat(),
        "available": not has_conflict,
        "calendar_connected": calendar_sync.get_calendar_service() is not None,
    }


@app.post("/calendar/book")
async def calendar_book(
    payload: CalendarBookRequest, request: Request
) -> dict[str, Any]:
    user = get_current_user(request)
    start = parse_iso_datetime(payload.start_time)
    end = start + timedelta(minutes=payload.duration_minutes)
    timezone_name = payload.timezone or get_tz_from_zip(None)

    if calendar_sync.check_conflict(start.isoformat(), end.isoformat()):
        raise HTTPException(status_code=409, detail="Requested slot is unavailable.")

    description = payload.description or "Booked from API"
    conn = get_db_connection()
    if payload.lead_id is not None:
        fetch_lead_for_client(conn, user["client_id"], payload.lead_id)

    event_id = create_calendar_event(
        payload.title, description, start, payload.duration_minutes, timezone_name
    )
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO appointments "
        "(lead_id, client_id, event_id, title, description, "
        "start_time, end_time, timezone, status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            payload.lead_id,
            user["client_id"],
            event_id,
            payload.title,
            description,
            start.isoformat(),
            end.isoformat(),
            timezone_name,
            "scheduled",
        ),
    )
    appointment_id = cursor.lastrowid
    conn.commit()
    conn.close()
    logging.info("User %s booked appointment %s", user["username"], appointment_id)
    return {
        "appointment_id": appointment_id,
        "event_id": event_id,
        "start_time": start.isoformat(),
        "end_time": end.isoformat(),
        "timezone": timezone_name,
        "status": "scheduled",
    }


@app.post("/calendar/reschedule")
async def calendar_reschedule(
    payload: CalendarRescheduleRequest, request: Request
) -> dict[str, Any]:
    user = get_current_user(request)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM appointments WHERE id=? AND client_id=?",
        (payload.appointment_id, user["client_id"]),
    )
    appointment = cursor.fetchone()
    if not appointment:
        conn.close()
        raise HTTPException(status_code=404, detail="Appointment not found")

    start = parse_iso_datetime(payload.new_start_time)
    end = start + timedelta(minutes=payload.duration_minutes)
    if appointment["event_id"]:
        calendar_sync.reschedule_event(
            appointment["event_id"], start.isoformat(), payload.duration_minutes
        )
    cursor.execute(
        "UPDATE appointments SET start_time=?, end_time=?, status=? WHERE id=?",
        (start.isoformat(), end.isoformat(), "rescheduled", payload.appointment_id),
    )
    conn.commit()
    conn.close()
    return {
        "appointment_id": payload.appointment_id,
        "start_time": start.isoformat(),
        "end_time": end.isoformat(),
        "status": "rescheduled",
    }


@app.post("/calendar/cancel")
async def calendar_cancel(
    payload: CalendarCancelRequest, request: Request
) -> dict[str, Any]:
    user = get_current_user(request)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM appointments WHERE id=? AND client_id=?",
        (payload.appointment_id, user["client_id"]),
    )
    appointment = cursor.fetchone()
    if not appointment:
        conn.close()
        raise HTTPException(status_code=404, detail="Appointment not found")

    if appointment["event_id"]:
        calendar_sync.cancel_event(appointment["event_id"])
    cursor.execute(
        "UPDATE appointments SET status=? WHERE id=?",
        ("cancelled", payload.appointment_id),
    )
    conn.commit()
    conn.close()
    return {"appointment_id": payload.appointment_id, "status": "cancelled"}


@app.get("/dashboard")
async def show_dashboard(request: Request):
    user = get_current_user(request)
    require_role(user, ["admin", "agent"])
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT name, phone, zip, status, ai_notes FROM leads WHERE client_id=? ORDER BY id DESC",
        (user["client_id"],),
    )
    leads = cursor.fetchall()
    conn.close()
    stats = get_booking_stats(user["client_id"])
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {"leads": leads, "stats": stats, "user": user},
    )


@app.post("/sms")
async def reply(request: Request, Body: str = Form(...), From: str = Form(...)):
    user = get_current_user(request)
    result = process_inbound_message(
        client_id=user["client_id"],
        from_number=From,
        body=Body,
        actor=user["username"],
        zip_code=user.get("zip"),
    )
    return {"reply": result["reply"]}


@app.post("/sms/webhook")
async def sms_webhook(
    Body: str = Form(...),
    From: str = Form(...),
    client_id: int = Form(...),
    zip_code: str | None = Form(default=None),
    x_webhook_token: str | None = Header(default=None),
) -> dict[str, Any]:
    import os

    expected_token = os.getenv("SMS_WEBHOOK_TOKEN")
    if expected_token and x_webhook_token != expected_token:
        raise HTTPException(status_code=401, detail="Invalid webhook token")

    return process_inbound_message(
        client_id=client_id,
        from_number=From,
        body=Body,
        actor=f"client-{client_id}",
        zip_code=zip_code,
    )


@app.post("/crm/sync-lead")
async def crm_sync_lead_api(payload: CrmSyncManualRequest) -> dict[str, bool]:
    success = crm.sync_lead_to_crm(payload.model_dump())
    return {"success": success}


@app.post("/crm/sync-lead/{lead_id}")
async def crm_sync_lead_by_id(lead_id: int, request: Request) -> dict[str, bool]:
    user = get_current_user(request)
    conn = get_db_connection()
    lead = fetch_lead_for_client(conn, user["client_id"], lead_id)
    payload = serialize_lead(conn, lead, include_related=False)
    conn.close()
    success = crm.sync_lead_to_crm(payload)
    return {"success": success}


@app.get("/followups")
async def list_followups(
    request: Request, sent: bool | None = Query(default=None)
) -> dict[str, list[dict[str, Any]]]:
    user = get_current_user(request)
    conn = get_db_connection()
    cursor = conn.cursor()
    query = """
        SELECT followups.id, followups.lead_id, followups.message, followups.due_time, followups.sent
        FROM followups
        JOIN leads ON leads.id = followups.lead_id
        WHERE leads.client_id = ?
    """
    params: list[Any] = [user["client_id"]]
    if sent is not None:
        query += " AND followups.sent = ?"
        params.append(int(sent))
    query += " ORDER BY followups.id DESC"
    cursor.execute(query, params)
    items = [
        {
            "id": row["id"],
            "lead_id": row["lead_id"],
            "message": row["message"],
            "due_time": row["due_time"],
            "sent": bool(row["sent"]),
        }
        for row in cursor.fetchall()
    ]
    conn.close()
    return {"items": items}


@app.patch("/followups/{followup_id}")
async def update_followup(
    followup_id: int, payload: FollowupUpdateRequest, request: Request
) -> dict[str, Any]:
    user = get_current_user(request)
    updates = payload.model_dump(exclude_none=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No updates supplied.")

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT followups.id, followups.lead_id, followups.message, followups.due_time, followups.sent
        FROM followups
        JOIN leads ON leads.id = followups.lead_id
        WHERE followups.id = ? AND leads.client_id = ?
        """,
        (followup_id, user["client_id"]),
    )
    followup = cursor.fetchone()
    if not followup:
        conn.close()
        raise HTTPException(status_code=404, detail="Follow-up not found")

    db_updates = dict(updates)
    if "sent" in db_updates:
        db_updates["sent"] = int(db_updates["sent"])
    assignments = ", ".join(f"{key}=?" for key in db_updates)
    cursor.execute(
        f"UPDATE followups SET {assignments} WHERE id=?",  # nosec B608
        [*db_updates.values(), followup_id],
    )
    conn.commit()
    cursor.execute(
        "SELECT id, lead_id, message, due_time, sent FROM followups WHERE id=?",
        (followup_id,),
    )
    updated = cursor.fetchone()
    conn.close()
    return {
        "id": updated["id"],
        "lead_id": updated["lead_id"],
        "message": updated["message"],
        "due_time": updated["due_time"],
        "sent": bool(updated["sent"]),
    }


@app.post("/webchat/session")
async def create_webchat_session(
    payload: WebchatSessionCreateRequest,
) -> dict[str, Any]:
    session_id = secrets.token_hex(12)
    conn = get_db_connection()
    conn.execute(
        "INSERT INTO webchat_sessions (session_id, client_id, user_id, created_at) VALUES (?, ?, ?, ?)",
        (session_id, payload.client_id, payload.user_id, utc_now().isoformat()),
    )
    conn.commit()
    conn.close()
    return {
        "session_id": session_id,
        "client_id": payload.client_id,
        "user_id": payload.user_id,
    }


@app.post("/webchat")
async def webchat_endpoint(payload: WebchatMessageRequest) -> dict[str, Any]:
    conn = get_db_connection()
    cursor = conn.cursor()
    session_id = payload.session_id
    client_id = payload.client_id

    if session_id:
        cursor.execute(
            "SELECT session_id, client_id, user_id FROM webchat_sessions WHERE session_id=?",
            (session_id,),
        )
        session = cursor.fetchone()
        if not session:
            conn.close()
            raise HTTPException(status_code=404, detail="Webchat session not found")
        client_id = session["client_id"]
        user_id = session["user_id"]
    else:
        if client_id is None:
            conn.close()
            raise HTTPException(
                status_code=400, detail="client_id is required when starting a chat."
            )
        user_id = payload.user_id
        session_id = secrets.token_hex(12)
        cursor.execute(
            "INSERT INTO webchat_sessions (session_id, client_id, user_id, created_at) VALUES (?, ?, ?, ?)",
            (session_id, client_id, user_id, utc_now().isoformat()),
        )

    ai_reply = handle_webchat_message(user_id, payload.message)
    now = utc_now().isoformat()
    cursor.execute(
        "INSERT INTO webchat_messages (session_id, sender, message, created_at) VALUES (?, ?, ?, ?)",
        (session_id, "user", payload.message, now),
    )
    cursor.execute(
        "INSERT INTO webchat_messages (session_id, sender, message, created_at) VALUES (?, ?, ?, ?)",
        (session_id, "assistant", ai_reply, now),
    )
    conn.commit()
    conn.close()
    return {"session_id": session_id, "client_id": client_id, "reply": ai_reply}


@app.get("/webchat/history/{session_id}")
async def webchat_history(session_id: str, request: Request) -> dict[str, Any]:
    user = get_current_user(request)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT session_id, client_id, user_id, created_at FROM webchat_sessions WHERE session_id=?",
        (session_id,),
    )
    session = cursor.fetchone()
    if not session or session["client_id"] != user["client_id"]:
        conn.close()
        raise HTTPException(status_code=404, detail="Webchat session not found")

    cursor.execute(
        "SELECT id, sender, message, created_at FROM webchat_messages WHERE session_id=? ORDER BY id ASC",
        (session_id,),
    )
    messages = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return {
        "session_id": session["session_id"],
        "client_id": session["client_id"],
        "user_id": session["user_id"],
        "messages": messages,
    }


@app.get("/audit/logs")
async def audit_logs(
    request: Request, limit: int = Query(default=50, ge=1, le=200)
) -> dict[str, Any]:
    user = get_current_user(request)
    require_role(user, ["admin"])
    return {"items": tail_log_lines(limit)}


@app.post("/voice/call")
async def voice_call(payload: VoiceCallRequest, request: Request) -> dict[str, Any]:
    import base64

    get_current_user(request)
    try:
        audio_data = base64.b64decode(payload.audio)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid audio data")

    result = handle_voice_call(audio_data, payload.format)
    return result
