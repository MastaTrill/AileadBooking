# Admin panel enhancements module (stub)

import csv
import io
import os
import sqlite3


DB_PATH = os.getenv("DATABASE_PATH", "leads.db")


def filter_leads(criteria):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    query = (
        "SELECT id, name, phone, zip, status, last_msg, ai_notes FROM leads WHERE 1=1"
    )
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
        writer.writerow(lead)
    return output.getvalue()


def add_note_to_lead(lead_id, note):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE leads SET ai_notes = ? WHERE id = ?", (note, lead_id))
    conn.commit()
    conn.close()
