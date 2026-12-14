from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    mqtt_host: str = os.getenv("MQTT_HOST", "broker")
    mqtt_port: int = int(os.getenv("MQTT_PORT", "1883"))
    mqtt_user: str = os.getenv("MQTT_USER", "home")
    mqtt_pass: str = os.getenv("MQTT_PASS", "")
    owner_user: str = os.getenv("OWNER_USER", "")
    owner_pass: str = os.getenv("OWNER_PASS", "")
    db_path: Path = Path(os.getenv("DB_PATH", "/dbase/homeiq.db"))
    session_secret: str = os.getenv("SESSION_SECRET", "")
    session_hours: int = int(os.getenv("SESSION_HOURS", "24"))
    cookie_secure: bool = _env_bool("COOKIE_SECURE", False)

    @property
    def signing_secret(self) -> str:
        return self.session_secret or f"homeiq:{self.owner_user}:{self.owner_pass}"
