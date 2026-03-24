# Analytics dashboard module (stub)

import os
import sqlite3


DB_PATH = os.getenv("DATABASE_PATH", "leads.db")


def get_booking_stats(client_id=None):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    if client_id is not None:
        cursor.execute("SELECT COUNT(*) FROM leads WHERE client_id=?", (client_id,))
        total_leads = cursor.fetchone()[0]
        cursor.execute(
            "SELECT COUNT(*) FROM leads WHERE client_id=? AND status LIKE '%book%'",
            (client_id,),
        )
        booked_leads = cursor.fetchone()[0]
        booking_rate = (booked_leads / total_leads) * 100 if total_leads else 0
        cursor.execute(
            "SELECT zip, COUNT(*) FROM leads WHERE client_id=? GROUP BY zip",
            (client_id,),
        )
        sources = dict(cursor.fetchall())
    else:
        cursor.execute("SELECT COUNT(*) FROM leads")
        total_leads = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM leads WHERE status LIKE '%book%'")
        booked_leads = cursor.fetchone()[0]
        booking_rate = (booked_leads / total_leads) * 100 if total_leads else 0
        cursor.execute("SELECT zip, COUNT(*) FROM leads GROUP BY zip")
        sources = dict(cursor.fetchall())
    avg_response_time = None
    conn.close()
    return {
        "total_leads": total_leads,
        "booked_leads": booked_leads,
        "booking_rate": booking_rate,
        "avg_response_time": avg_response_time,
        "lead_sources": sources,
    }
