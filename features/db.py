import os
from contextlib import contextmanager
from typing import Any, Generator, Optional

from dotenv import load_dotenv

load_dotenv()

USE_SUPABASE = os.getenv("USE_SUPABASE", "false").lower() == "true"
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")

_supabase_client = None


def get_supabase_client():
    global _supabase_client
    if not USE_SUPABASE:
        return None
    if _supabase_client is None and SUPABASE_URL and SUPABASE_KEY:
        from supabase import create_client

        _supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
    return _supabase_client


@contextmanager
def get_db() -> Generator[Any, None, None]:
    """Context manager for database connection."""
    if USE_SUPABASE:
        yield {"type": "supabase", "client": get_supabase_client()}
    else:
        import sqlite3

        DB_PATH = os.getenv("DATABASE_PATH", "leads.db")
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        try:
            yield {"type": "sqlite", "conn": conn}
        finally:
            conn.close()


def query_all(query: str, params: tuple = ()) -> list[dict]:
    """Execute a SELECT query and return all results as list of dicts."""
    if USE_SUPABASE:
        supabase = get_supabase_client()
        if supabase is None:
            return []

        query = query.strip()
        if not query.upper().startswith("SELECT"):
            return []

        parts = query.upper().split("WHERE")
        table = parts[0].replace("SELECT", "").replace("FROM", "").strip()

        filters = {}
        if len(parts) > 1:
            where_part = query[len(parts[0]) + 5 :]
            for w in where_part.split("AND"):
                w = w.strip()
                if "=" in w:
                    key, val = w.split("=")
                    key = key.strip()
                    val = val.strip().strip("'\"?")
                    if "?" in w:
                        idx = int(val) - 1
                        if idx < len(params):
                            val = params[idx]
                    if val:
                        filters[key] = val

        q = supabase.table(table).select("*")
        for k, v in filters.items():
            q = q.eq(k, v)
        result = q.execute()
        return [dict(r) for r in result.data] if result.data else []
    else:
        import sqlite3

        DB_PATH = os.getenv("DATABASE_PATH", "leads.db")
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(query, params)
        rows = cur.fetchall()
        conn.close()
        return [dict(row) for row in rows]


def query_one(query: str, params: tuple = ()) -> Optional[dict]:
    """Execute a SELECT query and return first result as dict."""
    results = query_all(query, params)
    return results[0] if results else None


def execute(query: str, params: tuple = ()) -> int:
    """Execute INSERT/UPDATE/DELETE and return rows affected."""
    if USE_SUPABASE:
        supabase = get_supabase_client()
        if supabase is None:
            return 0

        query = query.strip().upper()
        if query.startswith("INSERT"):
            return _execute_insert_supabase(query, params)
        elif query.startswith("UPDATE"):
            return _execute_update_supabase(query, params)
        elif query.startswith("DELETE"):
            return _execute_delete_supabase(query, params)
        return 0
    else:
        import sqlite3

        DB_PATH = os.getenv("DATABASE_PATH", "leads.db")
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute(query, params)
        conn.commit()
        rows_affected = cur.rowcount
        conn.close()
        return rows_affected


def _execute_insert_supabase(query: str, params: tuple) -> int:
    from supabase import create_client

    supabase = get_supabase_client()
    if supabase is None:
        return 0

    match = query.replace("INSERT INTO", "").split("VALUES")
    if len(match) < 2:
        return 0

    table = match[0].strip()
    cols_match = query.split("(")[1].split(")")[0] if "(" in query else ""
    cols = [c.strip() for c in cols_match.split(",")] if cols_match else []

    vals_str = match[1].strip().replace("(", "").replace(")", "")
    values = [v.strip().strip("'\"") for v in vals_str.split(",")]

    if len(cols) != len(values):
        return 0

    data = dict(zip(cols, values))
    result = supabase.table(table).insert(data).execute()
    return 1 if result.data else 0


def _execute_update_supabase(query: str, params: tuple) -> int:
    supabase = get_supabase_client()
    if supabase is None:
        return 0

    table = query.split("UPDATE")[1].split("SET")[0].strip()
    set_part = query.split("SET")[1].split("WHERE")[0]

    updates = {}
    for pair in set_part.split(","):
        if "=" in pair:
            k, v = pair.split("=")
            updates[k.strip()] = v.strip().strip("'\"") if v.strip() else None

    where_part = query.split("WHERE")[1]
    filters = {}
    for pair in where_part.split("AND"):
        if "=" in pair:
            k, v = pair.split("=")
            filters[k.strip()] = v.strip().strip("'\"") if v.strip() else None

    result = supabase.table(table).update(updates).match(filters).execute()
    return len(result.data) if result.data else 0


def _execute_delete_supabase(query: str, params: tuple) -> int:
    supabase = get_supabase_client()
    if supabase is None:
        return 0

    table = query.split("DELETE FROM")[1].split("WHERE")[0].strip()
    where_part = query.split("WHERE")[1]

    filters = {}
    for pair in where_part.split("AND"):
        if "=" in pair:
            k, v = pair.split("=")
            filters[k.strip()] = v.strip().strip("'\"") if v.strip() else None

    result = supabase.table(table).delete().match(filters).execute()
    return len(result.data) if result.data else 0


def get_last_row_id() -> int:
    """Get the last inserted row ID."""
    if USE_SUPABASE:
        return 0
    else:
        import sqlite3

        DB_PATH = os.getenv("DATABASE_PATH", "leads.db")
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT last_insert_rowid()")
        row_id = cur.fetchone()[0]
        conn.close()
        return row_id
