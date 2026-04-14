import os
from datetime import UTC, datetime, timedelta

from features.db import USE_SUPABASE

DB_PATH = os.getenv("DATABASE_PATH", "leads.db")


def schedule_followup(lead_id, message, delay_hours):
    due_time = (datetime.now(UTC) + timedelta(hours=delay_hours)).isoformat()

    if USE_SUPABASE:
        from features.db import get_supabase_client

        supabase = get_supabase_client()
        if supabase:
            supabase.table("followups").insert(
                {
                    "lead_id": lead_id,
                    "message": message,
                    "due_time": due_time,
                    "sent": 0,
                }
            ).execute()
        return

    import sqlite3

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO followups (lead_id, message, due_time) VALUES (?, ?, ?)",
        (lead_id, message, due_time),
    )
    conn.commit()
    conn.close()


def get_pending_followups():
    if USE_SUPABASE:
        from features.db import get_supabase_client

        supabase = get_supabase_client()
        if supabase is None:
            return []

        result = supabase.table("followups").select("*").eq("sent", 0).execute()
        return result.data
    else:
        import sqlite3

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM followups WHERE sent = 0")
        rows = cursor.fetchall()
        conn.close()
        return rows


def mark_followup_sent(followup_id):
    if USE_SUPABASE:
        from features.db import get_supabase_client

        supabase = get_supabase_client()
        if supabase:
            supabase.table("followups").update({"sent": 1}).eq(
                "id", followup_id
            ).execute()
        return

    import sqlite3

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE followups SET sent = 1 WHERE id = ?", (followup_id,))
    conn.commit()
    conn.close()
