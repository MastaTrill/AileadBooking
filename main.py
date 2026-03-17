# --- Voice Call Integration Endpoint ---
# (Removed duplicate register definition)

# (Removed duplicate require_role definition)


import os
import sqlite3
import secrets
from fastapi import (
    FastAPI,
    Request,
    Form,
    HTTPException,
)  # Removed unused import: Depends
from fastapi.templating import Jinja2Templates
from fastapi.responses import JSONResponse
from typing import Any
from dotenv import load_dotenv
from email_utils import send_email
from alerts import send_alert
from features import crm, calendar_sync
from features.followup import schedule_followup
from features.escalation import is_urgent, notify_owner
from features.webchat import handle_webchat_message

## Removed unused import: detect_language
from features.admin_panel import filter_leads
from features.analytics import get_booking_stats
from features.multiclient import (
    hash_password,
    authenticate_user,
    validate_username,
    validate_password,
    create_user,
    get_client_data,
    reset_user_password,
)
from fastapi import Body as FastBody
from datetime import datetime, timedelta
import logging

logging.basicConfig(
    filename="audit.log", level=logging.INFO, format="%(asctime)s %(message)s"
)

load_dotenv()

app = FastAPI()
templates = Jinja2Templates(directory="templates")

# --- Session management ---
sessions = {}

# --- Voice Call Integration Endpoint ---

# (Removed duplicate register definition)
# --- Admin Panel Endpoints ---


# --- User session helper ---
SESSION_TIMEOUT = 1800  # 30 minutes


def get_current_user(request: Request) -> dict:
    session_id = request.cookies.get("session_id")
    if not session_id or session_id not in sessions:
        raise HTTPException(status_code=401, detail="Not authenticated")
    session = sessions[session_id]
    if (
        "last_active" in session
        and (datetime.utcnow() - session["last_active"]).total_seconds()
        > SESSION_TIMEOUT
    ):
        del sessions[session_id]
        raise HTTPException(status_code=401, detail="Session expired")
    session["last_active"] = datetime.utcnow()
    return session


# (Removed duplicate require_role definition)


# --- Admin-only: Filter leads ---
@app.post("/admin/filter-leads")
async def filter_leads_api(criteria: dict, request: Request):
    user = get_current_user(request)
    require_role(user, ["admin"])
    criteria = dict(criteria)
    criteria["client_id"] = user["client_id"]
    results = filter_leads(criteria)
    return {"leads": results}


# --- Profile (Any Authenticated User) ---
@app.post("/profile")
async def update_profile(request: Request):
    user = get_current_user(request)
    data = await request.json()
    new_password = data.get("new_password")
    email = data.get("email")
    conn = sqlite3.connect("leads.db")
    cursor = conn.cursor()
    if new_password:
        if not validate_password(new_password):
            conn.close()
            raise HTTPException(
                status_code=400,
                detail="Password must be at least 8 characters, include a letter and a number.",
            )
        cursor.execute(
            "UPDATE users SET password=? WHERE username=?",
            (hash_password(new_password), user["username"]),
        )
        logging.info("User %s updated password.", user["username"])
    if email:
        cursor.execute(
            "UPDATE users SET email=? WHERE username=?", (email, user["username"])
        )
        logging.info("User %s updated email to %s.", user["username"], email)
    conn.commit()
    conn.close()
    return {"message": "Profile updated"}


# --- Password Reset Endpoint ---
@app.post("/reset-password")
async def reset_password(
    username: str = FastBody(...),
    new_password: str = FastBody(...),
    email: str = FastBody(None),
):
    try:
        reset_user_password(username, new_password)
        logging.info("Password reset for user %s.", username)
        if email:
            send_email(
                email,
                "AileadBooking Password Reset",
                f"Hello {username}, your password has been reset.",
            )
        return {"message": "Password reset successful"}
    except Exception as e:
        raise HTTPException(
            status_code=400, detail=f"Password reset failed: {e}"
        ) from e


# --- User Registration Endpoint ---
@app.post("/register")
async def register(
    username: str = FastBody(...),
    password: str = FastBody(...),
    client_id: int = FastBody(...),
    email: str = FastBody(None),
    role: str = FastBody("client"),
):
    print(f"[DEBUG register] username={username}, password={password}, role={role}")
    if not validate_username(username):
        print(f"[DEBUG register] Invalid username: {username}")
        raise HTTPException(
            status_code=400,
            detail="Invalid username. Use 3-32 letters, numbers, _ or -.",
        )
    if not validate_password(password):
        print(f"[DEBUG register] Invalid password: {password}")
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 8 characters, include a letter and a number.",
        )
    if role not in ("admin", "agent", "client"):
        print(f"[DEBUG register] Invalid role: {role}")
        raise HTTPException(status_code=400, detail="Invalid role.")
    try:
        create_user(username, password, client_id, role)
        if email:
            send_email(
                email,
                "Welcome to AileadBooking",
                f"Hello {username}, your account has been created.",
            )
        print(f"[DEBUG register] Registration successful for {username}")
        return {"message": "Registration successful"}
    except Exception as e:
        print(f"[DEBUG register] Registration failed for {username}: {e}")
        raise HTTPException(status_code=400, detail=f"Registration failed: {e}") from e


# --- User Login Endpoint ---
@app.post("/login")
async def login(username: str = FastBody(...), password: str = FastBody(...)):
    print(f"[DEBUG login] username={username}, password={password}")
    if not validate_username(username):
        print(f"[DEBUG login] Invalid username: {username}")
        raise HTTPException(status_code=400, detail="Invalid username format.")
    if not validate_password(password):
        print(f"[DEBUG login] Invalid password: {password}")
        raise HTTPException(status_code=400, detail="Invalid password format.")
    role = authenticate_user(username, password)
    if role:
        # Fetch client_id for session
        conn = sqlite3.connect("leads.db")
        cursor = conn.cursor()
        cursor.execute("SELECT client_id FROM users WHERE username=?", (username,))
        row = cursor.fetchone()
        conn.close()
        if not row:
            print(f"[DEBUG login] User not found after authentication: {username}")
            raise HTTPException(status_code=401, detail="User not found")
        client_id = row[0]
        session_id = secrets.token_hex(16)
        sessions[session_id] = {
            "username": username,
            "client_id": client_id,
            "role": role,
        }
        print(f"[DEBUG login] Login successful for {username}, role={role}")
        resp = JSONResponse({"message": "Login successful", "role": role})
        resp.set_cookie("session_id", session_id, httponly=True)
        return resp
    print(f"[DEBUG login] Invalid credentials for {username}")
    raise HTTPException(status_code=401, detail="Invalid credentials")


# --- Role-based access control utility ---
def require_role(user, allowed_roles):
    if user.get("role") not in allowed_roles:
        raise HTTPException(status_code=403, detail="Insufficient permissions.")


# --- Example: Protected route for client data ---
@app.get("/my-leads")
async def my_leads(request: Request):
    user = get_current_user(request)
    return {"leads": get_client_data(user["client_id"])}


# --- DB Setup ---
def init_db():
    conn = sqlite3.connect("leads.db")
    c = conn.cursor()
    c.execute(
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
    # Table for follow-up tasks
    c.execute(
        """CREATE TABLE IF NOT EXISTS followups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        lead_id INTEGER,
        message TEXT,
        due_time TEXT,
        sent INTEGER DEFAULT 0
    )"""
    )
    conn.close()


init_db()


def get_tz_from_zip(zip_code):
    # Simple timezone lookup based on US region (first digit ranges)
    # This is a fallback when uszipcode is unavailable
    first_digit = str(zip_code)[0] if zip_code else ""
    # 0=AK/HI, 1=ME/VT/NH/MA/RI/CT/NJ, 2=DE/NY/PA/MD/DC/VA/WV/OH/MI
    # 3=NC/SC/GA/FL/AL/MS/TN/KY/IN/IL/WI/MN/IA/MO/ND/SD/NE/KS/OK/TX
    # 4=MT/WY/CO/NM/AZ/UT/ID/WA/OR/CA/NV
    # 5-9=CA/NV/AZ/OR/WA etc.
    tz_mapping = {
        "0": "America/Anchorage",  # Alaska/Hawaii
        "1": "America/New_York",  # Eastern
        "2": "America/New_York",  # Eastern
        "3": "America/Chicago",  # Central
        "4": "America/Denver",  # Mountain
        "5": "America/Los_Angeles",  # Pacific
        "6": "America/Denver",  # Mountain
        "7": "America/Los_Angeles",  # Pacific
        "8": "America/Chicago",  # Central
        "9": "America/Los_Angeles",  # Pacific
    }
    return tz_mapping.get(first_digit, "UTC")


@app.get("/")
def health_check():
    return {"status": "online", "bot": "LeadGen AI Active"}


# --- Dashboard (Agent/Admin Only) ---
@app.get("/dashboard")
async def show_dashboard(request: Request):
    user = get_current_user(request)
    require_role(user, ["admin", "agent"])
    conn = sqlite3.connect("leads.db")
    cursor = conn.cursor()
    cursor.execute(
        "SELECT name, phone, zip, status, ai_notes FROM leads ORDER BY id DESC"
    )
    leads = cursor.fetchall()
    conn.close()
    stats = get_booking_stats()
    return templates.TemplateResponse(
        "dashboard.html",
        {"request": request, "leads": leads, "stats": stats, "user": user},
    )


@app.post("/sms")
async def reply(request: Request, Body: str = Form(...), From: str = Form(...)):
    user = get_current_user(request)
    user_zip = user.get("zip", "75474")  # Extract from session or default
    user_tz = get_tz_from_zip(user_zip)
    user_client_id = user["client_id"]
    # user_lang = detect_language(Body)  # Removed unused variable
    ai_msg = None
    try:
        ai_msg = handle_webchat_message(user["username"], Body)
        if ai_msg and "ACTION:BOOK" in ai_msg:
            parts = ai_msg.split("|")
            if len(parts) > 1:
                local_time_str = parts[1].strip()
                try:
                    end_time = (
                        datetime.fromisoformat(local_time_str) + timedelta(minutes=30)
                    ).isoformat()
                    has_conflict = calendar_sync.check_conflict(
                        local_time_str, end_time
                    )
                    if has_conflict:
                        ai_msg = f"Sorry, there is a scheduling conflict at {local_time_str}. Please suggest another time."
                    else:
                        service = calendar_sync.get_calendar_service()
                        if service:
                            event = {
                                "summary": "Roofing Appointment",
                                "description": f"Lead phone: {From}",
                                "start": {
                                    "dateTime": local_time_str,
                                    "timeZone": user_tz,
                                },
                                "end": {"dateTime": end_time, "timeZone": user_tz},
                            }
                            if hasattr(service, "events"):
                                service.events().insert(
                                    calendarId="primary", body=event
                                ).execute()
                            ai_msg = f"Perfect! I've scheduled you for {local_time_str} ({user_tz})."
                        else:
                            ai_msg = (
                                "Could not access calendar. Please try again later."
                            )
                except Exception as e:
                    send_alert(f"Calendar scheduling error: {str(e)}")
                    ai_msg = "Error scheduling appointment."
        # Save/update lead in DB, associate with client_id
        conn = sqlite3.connect("leads.db")
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO leads (name, phone, zip, status, last_msg, client_id) VALUES (?, ?, ?, ?, ?, ?)",
            ("", From, user_zip, "Qualified", Body, user_client_id),
        )
        lead_id = cursor.lastrowid
        # Sync to CRM
        lead_data = {
            "name": "",
            "phone": From,
            "zip": user_zip,
            "status": "Qualified",
            "ai_notes": Body,
        }
        crm.sync_lead_to_crm(lead_data)
        # Schedule a follow-up in 24 hours if no booking
        if not (ai_msg and "ACTION:BOOK" in ai_msg):
            followup_msg = "Just checking in! Are you still interested in a quote?"
            schedule_followup(lead_id, followup_msg, delay_hours=24)
        # Escalate urgent leads
        if is_urgent(Body):
            notify_owner(f"From: {From}, Msg: {Body}")
        conn.commit()
        conn.close()
    except Exception as e:
        send_alert(f"SMS error: {str(e)}")
        ai_msg = "Sorry, there was an error processing your request."
    return {"reply": ai_msg}


# --- CRM Manual Sync Endpoint ---
@app.post("/crm/sync-lead")
async def crm_sync_lead_api(payload: dict):
    success = crm.sync_lead_to_crm(payload)
    return {"success": success}


# --- Background task to send follow-ups ---
def followup_worker():
    import smtplib  # Removed unused import: smtplib
    from email.mime.text import MIMEText  # Removed unused import: MIMEText
    import time  # Fixed time import
    from datetime import datetime

    TWILIO_SID = os.getenv("TWILIO_ACCOUNT_SID")
    TWILIO_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
    TWILIO_NUMBER = os.getenv("TWILIO_NUMBER")
    EMAIL_USER = os.getenv("EMAIL_USER")
    EMAIL_PASS = os.getenv("EMAIL_PASS")
    EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.example.com")
    EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
    while True:
        conn = sqlite3.connect("leads.db")
        cursor = conn.cursor()
        now = datetime.utcnow().isoformat()
        cursor.execute(
            "SELECT id, lead_id, message FROM followups WHERE sent=0 AND due_time<=?",
            (now,),
        )
        for row in cursor.fetchall():
            followup_id, lead_id, message = row
            cursor.execute(
                "SELECT phone, email FROM leads LEFT JOIN users ON leads.id=users.id WHERE leads.id=?",
                (lead_id,),
            )
            lead = cursor.fetchone()
            sent = False
            if lead:
                phone, email = lead if len(lead) == 2 else (lead[0], None)
                if TWILIO_SID and TWILIO_TOKEN and TWILIO_NUMBER and phone:
                    try:
                        from twilio.rest import Client as TwilioClient

                        twilio_client = TwilioClient(TWILIO_SID, TWILIO_TOKEN)
                        twilio_client.messages.create(
                            body=message, from_=TWILIO_NUMBER, to=phone
                        )
                        sent = True
                    except Exception as e:  # noqa: BLE001
                        send_alert("Follow-up SMS send error.")
                elif EMAIL_USER and EMAIL_PASS and email:
                    try:
                        msg = MIMEText(message)
                        msg["Subject"] = "AileadBooking Follow-Up"
                        msg["From"] = EMAIL_USER
                        msg["To"] = email
                        with smtplib.SMTP(EMAIL_HOST, EMAIL_PORT) as server:
                            server.starttls()
                            server.login(EMAIL_USER, EMAIL_PASS)
                            server.sendmail(EMAIL_USER, [email], msg.as_string())
                        sent = True
                    except Exception as e:  # noqa: BLE001
                        send_alert("Follow-up email send error.")
                if not sent:
                    try:
                        send_alert(f"Follow-up for lead {lead_id}: {message}")
                    except Exception as e:
                        pass
            cursor.execute("UPDATE followups SET sent=1 WHERE id=?", (followup_id,))
        conn.commit()
        conn.close()
        time.sleep(60)


# --- Web Chat Widget Endpoint ---
@app.post("/webchat")
async def webchat_endpoint(payload: dict):
    user_id = payload.get("user_id", "web")
    message = payload.get("message", "")
    if not message:
        return {"reply": "Please enter a message."}
    ai_reply = handle_webchat_message(user_id, message)
    return {"reply": ai_reply}
