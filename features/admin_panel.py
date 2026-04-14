import csv
import io
import os
from functools import reduce

from features.db import USE_SUPABASE

DB_PATH = os.getenv("DATABASE_PATH", "leads.db")


def filter_leads(criteria):
    if USE_SUPABASE:
        from features.db import get_supabase_client

        supabase = get_supabase_client()
        if supabase is None:
            return []

        q = supabase.table("leads").select(
            "id, name, phone, zip, status, last_msg, ai_notes"
        )

        if "client_id" in criteria:
            q = q.eq("client_id", criteria["client_id"])
        if "status" in criteria:
            q = q.eq("status", criteria["status"])
        if "phone" in criteria:
            q = q.ilike("phone", f"%{criteria['phone']}%")
        if "zip" in criteria:
            q = q.eq("zip", criteria["zip"])

        result = q.execute()
        return result.data
    else:
        import sqlite3

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        query = "SELECT id, name, phone, zip, status, last_msg, ai_notes FROM leads WHERE 1=1"
        params = []
        if "client_id" in criteria:
            query += " AND client_id=?"
            params.append(criteria["client_id"])
        if "status" in criteria:
            query += " AND status=?"
            params.append(criteria["status"])
        if "phone" in criteria:
            query += " AND phone LIKE ?"
            params.append(f"%{criteria['phone']}%")
        if "zip" in criteria:
            query += " AND zip=?"
            params.append(criteria["zip"])
        cursor.execute(query, params)
        results = cursor.fetchall()
        conn.close()
        return results


def export_leads_csv(client_id=None):
    if USE_SUPABASE:
        from features.db import get_supabase_client

        supabase = get_supabase_client()
        if supabase is None:
            return ""

        q = supabase.table("leads").select(
            "id, name, phone, zip, status, last_msg, ai_notes"
        )
        if client_id is not None:
            q = q.eq("client_id", client_id)
        result = q.execute()
        leads = result.data
    else:
        import sqlite3

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        if client_id is not None:
            cursor.execute(
                "SELECT id, name, phone, zip, status, last_msg, ai_notes FROM leads WHERE client_id=?",
                (client_id,),
            )
        else:
            cursor.execute(
                "SELECT id, name, phone, zip, status, last_msg, ai_notes FROM leads"
            )
        leads = cursor.fetchall()
        conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Name", "Phone", "Zip", "Status", "Last Msg", "AI Notes"])
    for lead in leads:
        if isinstance(lead, dict):
            writer.writerow(
                [
                    lead.get("id"),
                    lead.get("name"),
                    lead.get("phone"),
                    lead.get("zip"),
                    lead.get("status"),
                    lead.get("last_msg"),
                    lead.get("ai_notes"),
                ]
            )
        else:
            writer.writerow(lead)
    return output.getvalue()


def add_note_to_lead(lead_id, note):
    if USE_SUPABASE:
        from features.db import get_supabase_client

        supabase = get_supabase_client()
        if supabase:
            supabase.table("leads").update({"ai_notes": note}).eq(
                "id", lead_id
            ).execute()
        return

    import sqlite3

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE leads SET ai_notes = ? WHERE id = ?", (note, lead_id))
    conn.commit()
    conn.close()
