# Automated follow-up module (stub)

import os
import sqlite3
from datetime import UTC, datetime, timedelta

DB_PATH = os.getenv("DATABASE_PATH", "leads.db")


def schedule_followup(lead_id, message, delay_hours):
    due_time = (datetime.now(UTC) + timedelta(hours=delay_hours)).isoformat()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO followups (lead_id, message, due_time) VALUES (?, ?, ?)",
        (lead_id, message, due_time),
    )
    conn.commit()
    conn.close()
