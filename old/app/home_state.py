from __future__ import annotations

import copy
import threading
from typing import Any, Callable

from .database import utc_now


class HomeState:
    """Thread-safe unified state shared by REST, WebSocket and a future 3D view."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._data: dict[str, Any] = {
            "updated_at": utc_now(),
            "mqtt_connected": False,
            "mode": "presence",
            "settings": {"temp_low": 19.0, "temp_high": 22.0},
            "devices": {
                "temp_room": {
                    "online": False,
                    "temperature": None,
                    "humidity": None,
                    "co2": None,
                    "last_seen": None,
                },
                "mvt_couloir": {
                    "online": False,
                    "presence": None,
                    "last_seen": None,
                },
                "door_entree": {
                    "online": False,
                    "door": "unknown",
                    "auto_close": False,
                    "opened_at": None,
                    "auto_close_deadline": None,
                    "last_seen": None,
                },
                "heating_room": {
                    "online": False,
                    "state": "UNKNOWN",
                    "last_seen": None,
                },
                "room_light": {
                    "online": False,
                    "state": "UNKNOWN",
                    "last_seen": None,
                },
            },
            "alert": {
                "active": False,
                "level": None,
                "message": None,
                "device_id": None,
                "timestamp": None,
            },
            "recent_events": [],
        }

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self._data)

    def mutate(self, change: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
        with self._lock:
            change(self._data)
            self._data["updated_at"] = utc_now()
            return copy.deepcopy(self._data)

    def set_mqtt_connected(self, connected: bool) -> None:
        self.mutate(lambda data: data.__setitem__("mqtt_connected", connected))

    def set_mode(self, mode: str) -> None:
        self.mutate(lambda data: data.__setitem__("mode", mode))

    def set_settings(self, settings: dict[str, float]) -> None:
        def change(data: dict[str, Any]) -> None:
            data["settings"].update(settings)

        self.mutate(change)

    def update_device(self, device_id: str, **values: Any) -> None:
        def change(data: dict[str, Any]) -> None:
            data["devices"].setdefault(device_id, {}).update(values)

        self.mutate(change)

    def set_alert(self, alert: dict[str, Any]) -> None:
        self.mutate(lambda data: data.__setitem__("alert", alert))

    def acknowledge_alert(self) -> None:
        def change(data: dict[str, Any]) -> None:
            data["alert"]["active"] = False

        self.mutate(change)

    def set_recent_events(self, events: list[dict[str, Any]]) -> None:
        self.mutate(lambda data: data.__setitem__("recent_events", events[:50]))

    def add_recent_event(self, event: dict[str, Any]) -> None:
        def change(data: dict[str, Any]) -> None:
            data["recent_events"] = [event, *data["recent_events"]][:50]

        self.mutate(change)
