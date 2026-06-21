import os
import sqlite3
from contextlib import contextmanager

DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "repair_tracker.db")


def get_db_path() -> str:
    return os.environ.get("REPAIR_TRACKER_DB", DEFAULT_DB_PATH)


@contextmanager
def get_connection():
    db_path = get_db_path()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS repair_projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    room TEXT NOT NULL,
    budget REAL NOT NULL DEFAULT 0,
    supplier_quote REAL,
    actual_cost REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pending',
    payment_status TEXT NOT NULL DEFAULT 'unpaid',
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    amount REAL NOT NULL,
    payment_date TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    notes TEXT,
    FOREIGN KEY (project_id) REFERENCES repair_projects(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_projects_room ON repair_projects(room);
CREATE INDEX IF NOT EXISTS idx_projects_status ON repair_projects(status);
CREATE INDEX IF NOT EXISTS idx_projects_payment_status ON repair_projects(payment_status);
"""


def init_db():
    with get_connection() as conn:
        conn.executescript(SCHEMA_SQL)
