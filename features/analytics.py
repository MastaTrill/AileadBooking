import os

from features.db import USE_SUPABASE

DB_PATH = os.getenv("DATABASE_PATH", "leads.db")


def get_booking_stats(client_id=None):
    if USE_SUPABASE:
        from features.db import get_supabase_client

        supabase = get_supabase_client()
        if supabase is None:
            return {
                "total_leads": 0,
                "booked_leads": 0,
                "booking_rate": 0,
                "avg_response_time": None,
                "lead_sources": {},
            }

        q = supabase.table("leads").select("status, zip")

        if client_id is not None:
            q = q.eq("client_id", client_id)

        result = q.execute()
        leads = result.data

        total_leads = len(leads)
        booked_leads = sum(
            1 for lead in leads if lead.get("status", "").lower().find("book") >= 0
        )
        booking_rate = (booked_leads / total_leads) * 100 if total_leads else 0

        sources = {}
        for lead in leads:
            zip_code = lead.get("zip", "")
            if zip_code:
                sources[zip_code] = sources.get(zip_code, 0) + 1

        return {
            "total_leads": total_leads,
            "booked_leads": booked_leads,
            "booking_rate": booking_rate,
            "avg_response_time": None,
            "lead_sources": sources,
        }
    else:
        import sqlite3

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
