"""Check that the chat only runs safe, read-only queries. Makes no AI calls.

Run from the repo root:  python tests/check_chat_safety.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from lib import ai  # noqa: E402

BLOCKED = {
    "delete rows": "DELETE FROM orders",
    "drop a table": "DROP TABLE orders",
    "change values": "UPDATE orders SET gmv = 0",
    "add rows": "INSERT INTO customers SELECT * FROM customers",
    "two statements": "SELECT 1; DROP TABLE orders",
    "read a file": "SELECT * FROM read_csv('data/raw/stores.csv')",
    "read the key file": "SELECT * FROM read_text('.streamlit/secrets.toml')",
    "read from the web": "SELECT * FROM read_csv('https://example.com/x.csv')",
    "write a file": "COPY orders TO 'x.csv'",
    "change settings": "SET enable_external_access = true",
    "broken SQL": "SELEC 1",
    "very slow query": "SELECT count(*) FROM orders a, orders b, orders c WHERE a.gmv + b.gmv > c.gmv",
}

con, failed = ai.connect(), 0
for name, sql in BLOCKED.items():
    try:
        ai.run_sql(con, sql)
        failed += 1
        print(f"FAILED   {name}: it ran")
    except ai.QueryError:
        print(f"blocked  {name}")
rows = len(ai.run_sql(con, "SELECT * FROM orders"))
failed += rows != ai.MAX_ROWS
print(f"{'ok' if rows == ai.MAX_ROWS else 'FAILED'}       a normal query runs, capped at {rows} rows")
print("All checks passed" if not failed else f"{failed} checks failed")
sys.exit(bool(failed))
