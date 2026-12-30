import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "nexus.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            session_id TEXT,
            provider TEXT,
            model TEXT,
            prompt TEXT,
            response TEXT,
            input_tokens INTEGER DEFAULT 0,
            output_tokens INTEGER DEFAULT 0,
            total_tokens INTEGER DEFAULT 0,
            latency_ms INTEGER DEFAULT 0,
            ttft_ms INTEGER DEFAULT 0,
            cost REAL DEFAULT 0,
            cost_avoided REAL DEFAULT 0,
            status TEXT DEFAULT 'success',
            verdict TEXT DEFAULT 'ok',
            block_reason TEXT,
            trace_id TEXT
        )
    """)
    conn.commit()
    conn.close()


def log_request(**kwargs):
    conn = get_conn()
    columns = ",".join(kwargs.keys())
    placeholders = ",".join(["?"] * len(kwargs))
    conn.execute(
        f"INSERT INTO requests ({columns}) VALUES ({placeholders})",
        list(kwargs.values()),
    )
    conn.commit()
    conn.close()