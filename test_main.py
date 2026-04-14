import os

os.environ["USE_SUPABASE"] = "false"
os.environ["SUPABASE_URL"] = ""
os.environ["SUPABASE_KEY"] = ""

import sqlite3
from pathlib import Path

import main as main_module
from fastapi.testclient import TestClient

client = TestClient(main_module.app)


def reset_app_state():
    client.cookies.clear()
    conn = sqlite3.connect(main_module.DB_PATH)
    cursor = conn.cursor()
    for table in (
        "sessions",
        "lead_notes",
        "lead_tags",
        "appointments",
        "webchat_messages",
        "webchat_sessions",
        "followups",
        "leads",
        "users",
    ):
        cursor.execute(f"DELETE FROM {table}")
    conn.commit()
    conn.close()
    Path(main_module.AUDIT_LOG_PATH).write_text("", encoding="utf-8")


def register_user(username="testuser", role="agent", client_id=1):
    return client.post(
        "/register",
        json={
            "username": username,
            "password": "testpass1",
            "client_id": client_id,
            "role": role,
        },
    )


def login_user(username="testuser", password="testpass1"):
    return client.post("/login", json={"username": username, "password": password})


def seed_lead(client_id=1, name="Lead", phone="5551112222", status="Qualified"):
    conn = sqlite3.connect(main_module.DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO leads (name, phone, zip, status, last_msg, ai_notes, client_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (name, phone, "75001", status, "Hello", "Initial note", client_id),
    )
    lead_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return lead_id


def seed_followup(lead_id, message="Ping", sent=0):
    conn = sqlite3.connect(main_module.DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO followups (lead_id, message, due_time, sent) VALUES (?, ?, ?, ?)",
        (lead_id, message, "2026-03-17T10:00:00+00:00", sent),
    )
    followup_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return followup_id


def test_health_check():
    reset_app_state()
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "online"


def test_auth_pages_render():
    reset_app_state()
    assert client.get("/login").status_code == 200
    assert client.get("/register").status_code == 200
    assert client.get("/reset-password").status_code == 200


def test_auth_me_and_logout_flow():
    reset_app_state()
    assert register_user(role="admin").status_code == 200
    login = login_user()
    assert login.status_code == 200

    me = client.get("/me")
    assert me.status_code == 200
    assert me.json()["username"] == "testuser"
    assert me.json()["client_id"] == 1

    logout = client.post("/logout")
    assert logout.status_code == 200
    assert client.get("/me").status_code == 401


def test_login_invalid_credentials():
    reset_app_state()
    register_user()
    r = client.post("/login", json={"username": "testuser", "password": "wrongpass"})
    assert r.status_code == 401


def test_password_reset_invalid_user():
    reset_app_state()
    r = client.post(
        "/reset-password", json={"username": "nouser", "new_password": "testpass1"}
    )
    assert r.status_code == 400


def test_leads_crud_and_client_scoping():
    reset_app_state()
    register_user(username="agent1", client_id=1)
    register_user(username="agent2", client_id=2)
    lead_one = seed_lead(client_id=1, name="Client One")
    lead_two = seed_lead(client_id=2, name="Client Two")

    assert login_user(username="agent1").status_code == 200
    listing = client.get("/leads")
    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["id"] == lead_one

    own = client.get(f"/leads/{lead_one}")
    assert own.status_code == 200
    assert own.json()["name"] == "Client One"

    blocked = client.get(f"/leads/{lead_two}")
    assert blocked.status_code == 404

    updated = client.patch(
        f"/leads/{lead_one}",
        json={"status": "Booked", "ai_notes": "Updated by API"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "Booked"

    note = client.post(f"/leads/{lead_one}/notes", json={"note": "Followed up"})
    assert note.status_code == 200

    refreshed = client.get(f"/leads/{lead_one}")
    assert refreshed.json()["notes"][0]["note"] == "Followed up"


def test_analytics_export_and_tags():
    reset_app_state()
    register_user(role="admin")
    lead_id = seed_lead(client_id=1, status="Booked")
    assert login_user().status_code == 200

    analytics = client.get("/analytics/summary")
    assert analytics.status_code == 200
    assert analytics.json()["total_leads"] == 1
    assert analytics.json()["booked_leads"] == 1

    export = client.get("/admin/leads/export")
    assert export.status_code == 200
    assert "Client One" not in export.text
    assert "Lead" in export.text

    tags = client.post(f"/admin/leads/{lead_id}/tags", json={"tags": ["hot", "vip"]})
    assert tags.status_code == 200
    assert tags.json()["tags"] == ["hot", "vip"]

    lead = client.get(f"/leads/{lead_id}")
    assert lead.json()["tags"] == ["hot", "vip"]


def test_calendar_endpoints(monkeypatch):
    reset_app_state()
    register_user(role="admin")
    lead_id = seed_lead()
    assert login_user().status_code == 200

    monkeypatch.setattr(main_module.calendar_sync, "check_conflict", lambda *_: False)
    monkeypatch.setattr(main_module.calendar_sync, "get_calendar_service", lambda: None)

    availability = client.get(
        "/calendar/availability",
        params={"start_time": "2026-03-17T10:00:00+00:00", "duration_minutes": 30},
    )
    assert availability.status_code == 200
    assert availability.json()["available"] is True

    booked = client.post(
        "/calendar/book",
        json={
            "lead_id": lead_id,
            "start_time": "2026-03-17T10:00:00+00:00",
            "duration_minutes": 30,
        },
    )
    assert booked.status_code == 200
    appointment_id = booked.json()["appointment_id"]

    rescheduled = client.post(
        "/calendar/reschedule",
        json={
            "appointment_id": appointment_id,
            "new_start_time": "2026-03-17T11:00:00+00:00",
            "duration_minutes": 30,
        },
    )
    assert rescheduled.status_code == 200
    assert rescheduled.json()["status"] == "rescheduled"

    cancelled = client.post("/calendar/cancel", json={"appointment_id": appointment_id})
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"


def test_crm_sync_by_lead_id(monkeypatch):
    reset_app_state()
    register_user()
    lead_id = seed_lead()
    assert login_user().status_code == 200

    monkeypatch.setattr(main_module.crm, "sync_lead_to_crm", lambda payload: True)
    resp = client.post(f"/crm/sync-lead/{lead_id}")
    assert resp.status_code == 200
    assert resp.json()["success"] is True


def test_webchat_history_flow(monkeypatch):
    reset_app_state()
    register_user()
    assert login_user().status_code == 200

    monkeypatch.setattr(main_module, "handle_webchat_message", lambda *_: "Hello back")

    session_resp = client.post(
        "/webchat/session", json={"client_id": 1, "user_id": "visitor-1"}
    )
    assert session_resp.status_code == 200
    session_id = session_resp.json()["session_id"]

    reply = client.post(
        "/webchat", json={"session_id": session_id, "message": "Hi there"}
    )
    assert reply.status_code == 200
    assert reply.json()["reply"] == "Hello back"

    history = client.get(f"/webchat/history/{session_id}")
    assert history.status_code == 200
    assert [msg["sender"] for msg in history.json()["messages"]] == [
        "user",
        "assistant",
    ]


def test_sms_webhook_and_followup_update(monkeypatch):
    reset_app_state()
    register_user()
    assert login_user().status_code == 200
    monkeypatch.setattr(main_module, "handle_webchat_message", lambda *_: "Thanks!")
    monkeypatch.setattr(main_module.crm, "sync_lead_to_crm", lambda payload: True)

    sms_token = os.getenv("SMS_WEBHOOK_TOKEN")
    headers = {"x-webhook-token": sms_token} if sms_token else {}

    webhook = client.post(
        "/sms/webhook",
        data={"Body": "Need help", "From": "+15555550123", "client_id": 1},
        headers=headers,
    )
    assert webhook.status_code == 200
    assert webhook.json()["reply"] == "Thanks!"
    assert webhook.json()["lead_id"] is not None

    followups = client.get("/followups")
    assert followups.status_code == 200
    assert len(followups.json()["items"]) == 1
    followup_id = followups.json()["items"][0]["id"]

    updated = client.patch(
        f"/followups/{followup_id}",
        json={"sent": True, "message": "Handled"},
    )
    assert updated.status_code == 200
    assert updated.json()["sent"] is True
    assert updated.json()["message"] == "Handled"


def test_dashboard_and_audit_logs():
    reset_app_state()
    register_user(role="admin")
    seed_lead(client_id=1, name="Dashboard Lead")
    assert login_user().status_code == 200

    dashboard = client.get("/dashboard")
    assert dashboard.status_code == 200
    assert "Powered by `/leads`, `/analytics/summary`, and `/me`." in dashboard.text
    assert "Loading your live dashboard data from the API." in dashboard.text

    Path(main_module.AUDIT_LOG_PATH).write_text(
        "2026-03-17 user updated lead\n2026-03-17 user created note\n",
        encoding="utf-8",
    )
    logs = client.get("/audit/logs", params={"limit": 1})
    assert logs.status_code == 200
    assert logs.json()["items"] == ["2026-03-17 user created note"]
