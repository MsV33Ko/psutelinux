"""SQLite storage. A new connection per operation keeps it thread-safe."""
import json
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS samples (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL,
    cpu_pct REAL, ram_pct REAL, swap_pct REAL, disk_root_pct REAL, max_temp_c REAL,
    net_bytes_sent INTEGER, net_bytes_recv INTEGER, raw_json TEXT);
CREATE INDEX IF NOT EXISTS idx_samples_ts ON samples (ts);
CREATE TABLE IF NOT EXISTS socket_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL, kind TEXT NOT NULL,
    laddr_ip TEXT, laddr_port INTEGER, raddr_ip TEXT, raddr_port INTEGER,
    status TEXT, pid INTEGER, proc_name TEXT, event_type TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_sockets_ts ON socket_events (ts);
CREATE TABLE IF NOT EXISTS errors (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL,
    source TEXT NOT NULL, err_type TEXT, message TEXT);
CREATE TABLE IF NOT EXISTS outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL,
    chat_id INTEGER NOT NULL, text TEXT NOT NULL);
"""


def db_path() -> Path:
    default = Path(__file__).resolve().parent.parent / "db"
    return Path(os.environ.get("PSUTELINUX_DATA_DIR") or default) / "psutelinux.db"


@contextmanager
def connect():
    conn = sqlite3.connect(db_path(), timeout=10)
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init() -> None:
    db_path().parent.mkdir(parents=True, exist_ok=True)
    with connect() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)


def insert_sample(snap: dict) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO samples (ts, cpu_pct, ram_pct, swap_pct, disk_root_pct,"
            " max_temp_c, net_bytes_sent, net_bytes_recv, raw_json)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (snap["ts"], snap["cpu_pct"], snap["ram"].get("percent"),
             snap["ram"].get("swap_percent"), snap["disk"].get("percent"),
             snap["max_temp_c"], snap["net"].get("bytes_sent"),
             snap["net"].get("bytes_recv"), json.dumps(snap)))


def insert_socket_events(rows: list) -> None:
    with connect() as conn:
        conn.executemany(
            "INSERT INTO socket_events (ts, kind, laddr_ip, laddr_port, status,"
            " pid, event_type) VALUES (?,?,?,?,?,?,?)", rows)


def insert_error(source: str, exc: Exception) -> None:
    with connect() as conn:
        conn.execute("INSERT INTO errors (ts, source, err_type, message) VALUES (?,?,?,?)",
                     (int(time.time()), source, type(exc).__name__, str(exc)))


OUTBOX_LIMIT = 500


def queue_message(chat_id: int, text: str) -> None:
    """Keep an undelivered message; only the newest OUTBOX_LIMIT are kept."""
    with connect() as conn:
        conn.execute("INSERT INTO outbox (ts, chat_id, text) VALUES (?,?,?)",
                     (int(time.time()), chat_id, text))
        conn.execute("DELETE FROM outbox WHERE id NOT IN"
                     " (SELECT id FROM outbox ORDER BY id DESC LIMIT ?)", (OUTBOX_LIMIT,))


def pending_messages(limit: int = 20) -> list:
    with connect() as conn:
        return conn.execute("SELECT id, ts, chat_id, text FROM outbox ORDER BY id LIMIT ?",
                            (limit,)).fetchall()


def delete_message(message_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM outbox WHERE id = ?", (message_id,))


def summary(hours: int):
    """(count, avg cpu, max cpu, avg ram, max ram, max temp) for the last N hours."""
    with connect() as conn:
        return conn.execute(
            "SELECT COUNT(*), AVG(cpu_pct), MAX(cpu_pct), AVG(ram_pct), MAX(ram_pct),"
            " MAX(max_temp_c) FROM samples WHERE ts >= ?",
            (int(time.time()) - hours * 3600,)).fetchone()


def prune(days: int) -> None:
    cutoff = int(time.time()) - days * 86400
    with connect() as conn:
        for table in ("samples", "socket_events", "errors", "outbox"):
            conn.execute(f"DELETE FROM {table} WHERE ts < ?", (cutoff,))
