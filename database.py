"""SQLite storage for opted-in users and bot settings."""
import os
import sqlite3
from pathlib import Path

DB_PATH = Path(os.getenv("DATABASE_PATH", "mine_bot.sqlite3"))

def connect():
    connection = sqlite3.connect(DB_PATH)
    connection.execute(
        """CREATE TABLE IF NOT EXISTS subscribers (
            chat_id INTEGER PRIMARY KEY,
            display_name TEXT NOT NULL,
            subscribed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    connection.execute(
        """CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )"""
    )
    return connection

def add_subscriber(chat_id: int, display_name: str) -> None:
    with connect() as db:
        db.execute(
            """INSERT INTO subscribers(chat_id, display_name)
               VALUES(?, ?)
               ON CONFLICT(chat_id) DO UPDATE SET display_name=excluded.display_name""",
            (chat_id, display_name[:100]),
        )

def remove_subscriber(chat_id: int) -> None:
    with connect() as db:
        db.execute("DELETE FROM subscribers WHERE chat_id = ?", (chat_id,))

def is_subscribed(chat_id: int) -> bool:
    with connect() as db:
        return db.execute(
            "SELECT 1 FROM subscribers WHERE chat_id = ?", (chat_id,)
        ).fetchone() is not None

def get_subscribers() -> list[int]:
    with connect() as db:
        return [row[0] for row in db.execute(
            "SELECT chat_id FROM subscribers ORDER BY subscribed_at"
        ).fetchall()]

def subscriber_count() -> int:
    with connect() as db:
        return int(db.execute("SELECT COUNT(*) FROM subscribers").fetchone()[0])

def set_setting(key: str, value: str) -> None:
    with connect() as db:
        db.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )

def get_setting(key: str, default: str = "") -> str:
    with connect() as db:
        row = db.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row[0] if row else default
