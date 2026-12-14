from contextlib import contextmanager
import os
import sqlite3
from datetime import datetime

from config import DB_PATH, DEFAULT_SETTINGS, DEVICES


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


@contextmanager
def connect_db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    db_dir = os.path.dirname(DB_PATH)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)

    with connect_db() as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS devices (
                device_id TEXT PRIMARY KEY,
                room TEXT,
                type TEXT,
                status TEXT DEFAULT 'offline',
                desired TEXT DEFAULT '-',
                reported TEXT DEFAULT '-',
                last_value TEXT DEFAULT '-',
                last_seen TEXT DEFAULT '-'
            );
            CREATE TABLE IF NOT EXISTS measurements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT,
                temperature REAL,
                humidity REAL,
                co2 INTEGER,
                presence INTEGER,
                door TEXT,
                recorded_at TEXT
            );
            CREATE TABLE IF NOT EXISTS settings (
                name TEXT PRIMARY KEY,
                value TEXT
            );
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message TEXT,
                created_at TEXT
            );
            """
        )

        for device_id, room, kind in DEVICES:
            if kind in ("light", "heating"):
                initial = "OFF"
            elif kind == "door":
                initial = "closed"
            else:
                initial = "-"
            conn.execute(
                "INSERT OR IGNORE INTO devices VALUES (?, ?, ?, 'offline', ?, ?, '-', '-')",
                (device_id, room, kind, initial, initial),
            )

        for name, value in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings VALUES (?, ?)", (name, value)
            )


def get_settings() -> dict:
    with connect_db() as conn:
        rows = conn.execute("SELECT name, value FROM settings").fetchall()
    settings = dict(DEFAULT_SETTINGS)
    settings.update({row["name"]: row["value"] for row in rows})
    return settings


def update_setting(name: str, value: str) -> None:
    with connect_db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO settings (name, value) VALUES (?, ?)",
            (name, str(value)),
        )


def save_event(message: str) -> None:
    try:
        with connect_db() as conn:
            conn.execute(
                "INSERT INTO events (message, created_at) VALUES (?, ?)",
                (message, now_str()),
            )
    except sqlite3.Error as error:
        print("Could not save event:", error, flush=True)


def get_device(device_id: str):
    with connect_db() as conn:
        return conn.execute(
            "SELECT * FROM devices WHERE device_id = ?", (device_id,)
        ).fetchone()


def update_device_status(device_id: str, status: str) -> None:
    with connect_db() as conn:
        conn.execute(
            "UPDATE devices SET status = ?, last_seen = ? WHERE device_id = ?",
            (status, now_str(), device_id),
        )


def update_device_desired(device_id: str, desired: str) -> None:
    with connect_db() as conn:
        conn.execute(
            "UPDATE devices SET desired = ? WHERE device_id = ?",
            (desired, device_id),
        )


def update_device_reported(device_id: str, reported: str, last_value: str | None = None) -> None:
    with connect_db() as conn:
        if last_value is not None:
            conn.execute(
                """
                UPDATE devices
                SET reported = ?, last_value = ?, status = 'online', last_seen = ?
                WHERE device_id = ?
                """,
                (reported, last_value, now_str(), device_id),
            )
        else:
            conn.execute(
                """
                UPDATE devices
                SET reported = ?, status = 'online', last_seen = ?
                WHERE device_id = ?
                """,
                (reported, now_str(), device_id),
            )


def save_measurement(
    device_id: str,
    summary: str,
    temperature=None,
    humidity=None,
    co2=None,
    presence=None,
    door=None,
) -> None:
    ts = now_str()
    with connect_db() as conn:
        conn.execute(
            """
            INSERT INTO measurements
                (device_id, temperature, humidity, co2, presence, door, recorded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (device_id, temperature, humidity, co2, presence, door, ts),
        )
        if door is not None:
            conn.execute(
                """
                UPDATE devices
                SET status = 'online', reported = ?, last_value = ?, last_seen = ?
                WHERE device_id = ?
                """,
                (door, summary, ts, device_id),
            )
        else:
            conn.execute(
                """
                UPDATE devices
                SET status = 'online', last_value = ?, last_seen = ?
                WHERE device_id = ?
                """,
                (summary, ts, device_id),
            )


def get_dashboard_data() -> dict:
    with connect_db() as conn:
        devices = conn.execute(
            "SELECT * FROM devices ORDER BY room, device_id"
        ).fetchall()
        latest = conn.execute(
            "SELECT * FROM measurements WHERE device_id = 'temp_room' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        history = conn.execute(
            "SELECT * FROM measurements ORDER BY id DESC LIMIT 20"
        ).fetchall()
        events = conn.execute(
            "SELECT * FROM events ORDER BY id DESC LIMIT 20"
        ).fetchall()
        stats = conn.execute(
            """
            SELECT AVG(temperature) AS avg_temp,
                   MIN(temperature) AS min_temp,
                   MAX(temperature) AS max_temp
            FROM measurements
            WHERE temperature IS NOT NULL
            """
        ).fetchone()
    return {
        "devices": devices,
        "latest": latest,
        "history": history,
        "events": events,
        "stats": stats,
        "settings": get_settings(),
    }