import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import config


def _connect():
    connection = sqlite3.connect(config.DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    Path(config.DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    with _connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL,
                mobile TEXT NOT NULL,
                payload TEXT NOT NULL
            )
            """
        )


def save_profile(final_profile: dict) -> int:
    init_db()
    profile = final_profile.get("profile", {})
    personal = profile.get("personal_details", {})
    payload = json.dumps(final_profile, ensure_ascii=False)
    created_at = datetime.now(timezone.utc).isoformat()

    with _connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO profiles (created_at, full_name, email, mobile, payload)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                created_at,
                personal.get("full_name", ""),
                personal.get("email", ""),
                personal.get("mobile", ""),
                payload,
            ),
        )
        return int(cursor.lastrowid)
