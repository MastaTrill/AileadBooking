import os
import sqlite3
from pathlib import Path

SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")

if not SUPABASE_KEY:
    env_path = Path(__file__).parent.parent / ".env"
    with open(env_path) as f:
        for line in f:
            if line.startswith("SUPABASE_KEY="):
                SUPABASE_KEY = line.split("=", 1)[1].strip()
                break

if not SUPABASE_KEY:
    print("Error: SUPABASE_KEY environment variable not set")
    print("Get it from: Supabase Dashboard -> Settings -> API -> service_role key")
    print("Then set: export SUPABASE_KEY=your_key_here")
    exit(1)

from supabase import create_client

SUPABASE_URL = os.environ.get(
    "SUPABASE_URL", "https://jvrstvviazzscmenvgqg.supabase.co"
)

SQLITE_DB = "./data/leads.db"


def get_sqlite_data(conn):
    cur = conn.cursor()
    data = {}

    tables = [
        "users",
        "leads",
        "followups",
        "sessions",
        "lead_notes",
        "lead_tags",
        "appointments",
        "webchat_sessions",
        "webchat_messages",
    ]
    for table in tables:
        cur.execute(f"SELECT * FROM {table}")  # nosec B608
        data[table] = cur.fetchall()
        print(f"  {table}: {len(data[table])} rows")

    return data


def migrate():
    if not SUPABASE_KEY:
        print("Error: SUPABASE_KEY environment variable not set")
        print("Get it from: Supabase Dashboard -> Settings -> API -> service_role key")
        print("Then set: export SUPABASE_KEY=your_key_here")
        return

    if not SUPABASE_URL:
        print("Error: SUPABASE_URL environment variable not set")
        return

    print(f"Connecting to Supabase: {SUPABASE_URL}")
    supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

    print("\nReading SQLite data...")
    conn = sqlite3.connect(SQLITE_DB)
    data = get_sqlite_data(conn)
    conn.close()

    print("\nMigrating data...")

    # Users
    if data["users"]:
        users_data = [
            {
                "id": row[0],
                "username": row[1],
                "password": row[2],
                "client_id": row[3],
                "email": row[4],
                "role": row[5],
            }
            for row in data["users"]
        ]
        supabase.table("users").insert(users_data).execute()
        print(f"  Migrated {len(users_data)} users")

    # Leads
    if data["leads"]:
        leads_data = [
            {
                "id": row[0],
                "name": row[1],
                "phone": row[2],
                "zip": row[3],
                "status": row[4],
                "last_msg": row[5],
                "ai_notes": row[6],
                "client_id": row[7],
            }
            for row in data["leads"]
        ]
        supabase.table("leads").insert(leads_data).execute()
        print(f"  Migrated {len(leads_data)} leads")

    # Followups
    if data["followups"]:
        followups_data = [
            {
                "id": row[0],
                "lead_id": row[1],
                "message": row[2],
                "due_time": row[3],
                "sent": row[4],
            }
            for row in data["followups"]
        ]
        supabase.table("followups").insert(followups_data).execute()
        print(f"  Migrated {len(followups_data)} followups")

    # Sessions
    if data["sessions"]:
        sessions_data = [
            {
                "session_id": row[0],
                "username": row[1],
                "client_id": row[2],
                "role": row[3],
                "created_at": row[4],
                "last_active": row[5],
            }
            for row in data["sessions"]
        ]
        supabase.table("sessions").insert(sessions_data).execute()
        print(f"  Migrated {len(sessions_data)} sessions")

    # Lead notes
    if data["lead_notes"]:
        lead_notes_data = [
            {
                "id": row[0],
                "lead_id": row[1],
                "note": row[2],
                "created_at": row[3],
                "created_by": row[4],
            }
            for row in data["lead_notes"]
        ]
        supabase.table("lead_notes").insert(lead_notes_data).execute()
        print(f"  Migrated {len(lead_notes_data)} lead notes")

    # Lead tags
    if data["lead_tags"]:
        lead_tags_data = [
            {"lead_id": row[0], "tag": row[1]} for row in data["lead_tags"]
        ]
        supabase.table("lead_tags").insert(lead_tags_data).execute()
        print(f"  Migrated {len(lead_tags_data)} lead tags")

    # Appointments
    if data["appointments"]:
        appointments_data = [
            {
                "id": row[0],
                "lead_id": row[1],
                "client_id": row[2],
                "event_id": row[3],
                "title": row[4],
                "description": row[5],
                "start_time": row[6],
                "end_time": row[7],
                "timezone": row[8],
                "status": row[9],
            }
            for row in data["appointments"]
        ]
        supabase.table("appointments").insert(appointments_data).execute()
        print(f"  Migrated {len(appointments_data)} appointments")

    # Webchat sessions
    if data["webchat_sessions"]:
        webchat_sessions_data = [
            {
                "session_id": row[0],
                "client_id": row[1],
                "user_id": row[2],
                "created_at": row[3],
            }
            for row in data["webchat_sessions"]
        ]
        supabase.table("webchat_sessions").insert(webchat_sessions_data).execute()
        print(f"  Migrated {len(webchat_sessions_data)} webchat sessions")

    # Webchat messages
    if data["webchat_messages"]:
        webchat_messages_data = [
            {
                "id": row[0],
                "session_id": row[1],
                "sender": row[2],
                "message": row[3],
                "created_at": row[4],
            }
            for row in data["webchat_messages"]
        ]
        supabase.table("webchat_messages").insert(webchat_messages_data).execute()
        print(f"  Migrated {len(webchat_messages_data)} webchat messages")

    print("\nMigration complete!")


if __name__ == "__main__":
    migrate()
