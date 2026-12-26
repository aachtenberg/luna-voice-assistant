import psycopg2
import tracing
from config import TIMESCALEDB_HOST, TIMESCALEDB_PORT, TIMESCALEDB_DATABASE, TIMESCALEDB_USER, TIMESCALEDB_PASSWORD


def query_timescaledb(sql: str) -> str:
    """Query TimescaleDB using SQL."""
    print(f"[TimescaleDB] Query: {sql}")
    if not TIMESCALEDB_PASSWORD:
        # There is no default password (config.py). Say what is missing rather
        # than let the server report a failed login.
        tracing.mark_error("ConfigError")
        return "TimescaleDB error: TIMESCALEDB_PASSWORD is not set."
    try:
        conn = psycopg2.connect(
            host=TIMESCALEDB_HOST,
            port=TIMESCALEDB_PORT,
            dbname=TIMESCALEDB_DATABASE,
            user=TIMESCALEDB_USER,
            password=TIMESCALEDB_PASSWORD,
            connect_timeout=10,
        )
        try:
            with conn.cursor() as cur:
                cur.execute(sql)
                rows = cur.fetchall()
                if not rows:
                    return "No data found."
                cols = [desc[0] for desc in cur.description]
                if len(rows) > 10:
                    rows = rows[:10]
                lines = []
                for row in rows:
                    lines.append(", ".join(f"{c}: {v}" for c, v in zip(cols, row)))
                return "\n".join(lines)
        finally:
            conn.close()
    except Exception as e:
        tracing.mark_error(type(e).__name__)
        return f"TimescaleDB error: {e}"
