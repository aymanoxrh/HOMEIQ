from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=NORMAL")
        return connection

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock, self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS telemetry (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    device_id TEXT NOT NULL,
                    temperature REAL,
                    humidity REAL,
                    co2 INTEGER,
                    raw_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_telemetry_timestamp
                    ON telemetry(timestamp);

                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    level TEXT NOT NULL,
                    device_id TEXT,
                    message TEXT NOT NULL,
                    raw_json TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_events_timestamp
                    ON events(timestamp DESC);

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )

    def add_telemetry(self, payload: dict[str, Any]) -> None:
        timestamp = str(payload.get("timestamp") or utc_now())
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO telemetry
                    (timestamp, device_id, temperature, humidity, co2, raw_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    timestamp,
                    str(payload.get("device_id") or "temp_room"),
                    payload.get("temperature"),
                    payload.get("humidity"),
                    payload.get("co2"),
                    json.dumps(payload, ensure_ascii=False),
                ),
            )

    def add_event(
        self,
        kind: str,
        message: str,
        level: str = "info",
        device_id: str | None = None,
        timestamp: str | None = None,
        raw: Any = None,
    ) -> dict[str, Any]:
        event_timestamp = timestamp or utc_now()
        raw_json = None if raw is None else json.dumps(raw, ensure_ascii=False)
        with self._lock, self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO events
                    (timestamp, kind, level, device_id, message, raw_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (event_timestamp, kind, level, device_id, message, raw_json),
            )
            event_id = cursor.lastrowid
        return {
            "id": event_id,
            "timestamp": event_timestamp,
            "kind": kind,
            "level": level,
            "device_id": device_id,
            "message": message,
        }

    def history(self, hours: float = 24, limit: int = 2000) -> list[dict[str, Any]]:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        cutoff_text = cutoff.isoformat().replace("+00:00", "Z")
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                """
                SELECT timestamp, temperature, humidity, co2
                FROM (
                    SELECT * FROM telemetry
                    WHERE timestamp >= ?
                    ORDER BY timestamp DESC
                    LIMIT ?
                )
                ORDER BY timestamp ASC
                """,
                (cutoff_text, limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def events(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, timestamp, kind, level, device_id, message
                FROM events
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_setting(self, key: str) -> str | None:
        with self._lock, self._connect() as connection:
            row = connection.execute(
                "SELECT value FROM settings WHERE key = ?", (key,)
            ).fetchone()
        return None if row is None else str(row["value"])

    def set_setting(self, key: str, value: Any) -> None:
        stored = value if isinstance(value, str) else json.dumps(value)
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO settings(key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at
                """,
                (key, stored, utc_now()),
            )
