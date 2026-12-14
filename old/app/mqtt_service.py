from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import paho.mqtt.client as mqtt

from .config import Settings
from .database import Database, utc_now
from .home_state import HomeState

LOGGER = logging.getLogger(__name__)

TOPICS = {
    "temp_telemetry": "homeiq/room/temp/telemetry",
    "temp_status": "homeiq/room/temp/status",
    "mvt_telemetry": "homeiq/couloir/mvt/telemetry",
    "mvt_status": "homeiq/couloir/mvt/status",
    "mvt_set": "homeiq/couloir/mvt/set",
    "door_telemetry": "homeiq/entree/door/telemetry",
    "door_status": "homeiq/entree/door/status",
    "door_set": "homeiq/entree/door/set",
    "heating_state": "homeiq/room/heating/state",
    "heating_status": "homeiq/room/heating/status",
    "heating_set": "homeiq/room/heating/set",
    "light_state": "homeiq/room/light/state",
    "light_status": "homeiq/room/light/status",
    "light_set": "homeiq/room/light/set",
    "mode": "homeiq/platform/mode",
    "settings": "homeiq/platform/settings",
    "alerts": "homeiq/platform/alerts",
}

STATUS_DEVICES = {
    TOPICS["temp_status"]: "temp_room",
    TOPICS["mvt_status"]: "mvt_couloir",
    TOPICS["door_status"]: "door_entree",
    TOPICS["heating_status"]: "heating_room",
    TOPICS["light_status"]: "room_light",
}

SUBSCRIPTIONS = [
    TOPICS["temp_telemetry"],
    TOPICS["temp_status"],
    TOPICS["mvt_telemetry"],
    TOPICS["mvt_status"],
    TOPICS["door_telemetry"],
    TOPICS["door_status"],
    TOPICS["heating_state"],
    TOPICS["heating_status"],
    TOPICS["light_state"],
    TOPICS["light_status"],
    TOPICS["mode"],
    TOPICS["settings"],
    TOPICS["alerts"],
]


class MqttService:
    def __init__(
        self,
        settings: Settings,
        database: Database,
        state: HomeState,
        notify: Callable[[dict[str, Any]], None],
    ) -> None:
        self.settings = settings
        self.database = database
        self.state = state
        self.notify = notify
        self.client: mqtt.Client | None = None

    def start(self) -> None:
        client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id="homeiq_dashboard",
        )
        if self.settings.mqtt_user:
            client.username_pw_set(self.settings.mqtt_user, self.settings.mqtt_pass)
        client.reconnect_delay_set(min_delay=2, max_delay=30)
        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        client.on_message = self._on_message
        self.client = client
        client.connect_async(
            self.settings.mqtt_host, self.settings.mqtt_port, keepalive=60
        )
        client.loop_start()

    def stop(self) -> None:
        if self.client is None:
            return
        try:
            self.client.disconnect()
            self.client.loop_stop()
        finally:
            self.client = None
            self.state.set_mqtt_connected(False)

    def publish(self, topic: str, payload: Any, retain: bool = False) -> bool:
        if self.client is None or not self.client.is_connected():
            return False
        body = payload if isinstance(payload, str) else json.dumps(payload)
        result = self.client.publish(topic, body, qos=1, retain=retain)
        return result.rc == mqtt.MQTT_ERR_SUCCESS

    def set_control(self, device: str, wanted: str) -> bool:
        topic = TOPICS["heating_set"] if device == "heating" else TOPICS["light_set"]
        device_id = "heating_room" if device == "heating" else "room_light"
        return self.publish(
            topic,
            {"device_id": device_id, "timestamp": utc_now(), "state": wanted},
        )

    def set_door(self, payload: dict[str, Any]) -> bool:
        return self.publish(TOPICS["door_set"], payload)

    def simulate_presence(self) -> bool:
        return self.publish(TOPICS["mvt_set"], {"simulate": "presence"})

    def set_mode(self, mode: str) -> bool:
        return self.publish(TOPICS["mode"], mode, retain=True)

    def set_thresholds(self, temp_low: float, temp_high: float) -> bool:
        return self.publish(
            TOPICS["settings"],
            {"temp_low": temp_low, "temp_high": temp_high},
            retain=True,
        )

    def _emit(self, event: dict[str, Any] | None = None) -> None:
        self.notify(
            {"type": "state", "homeState": self.state.snapshot(), "event": event}
        )

    def _record_event(
        self,
        kind: str,
        message: str,
        level: str = "info",
        device_id: str | None = None,
        timestamp: str | None = None,
        raw: Any = None,
    ) -> dict[str, Any]:
        event = self.database.add_event(
            kind, message, level=level, device_id=device_id,
            timestamp=timestamp, raw=raw,
        )
        self.state.add_recent_event(event)
        return event

    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        if reason_code.is_failure:
            LOGGER.warning("MQTT connection refused: %s", reason_code)
            self.state.set_mqtt_connected(False)
            self._emit()
            return
        for topic in SUBSCRIPTIONS:
            client.subscribe(topic, qos=1)
        self.state.set_mqtt_connected(True)
        self._emit()

    def _on_disconnect(self, client, userdata, flags, reason_code, properties) -> None:
        self.state.set_mqtt_connected(False)
        self._emit()

    @staticmethod
    def _parse_json(payload: bytes) -> dict[str, Any] | None:
        try:
            value = json.loads(payload.decode("utf-8"))
        except Exception:
            return None
        return value if isinstance(value, dict) else None

    def _on_message(self, client, userdata, message) -> None:
        topic = message.topic
        raw_text = message.payload.decode("utf-8", errors="replace").strip()
        try:
            if topic in STATUS_DEVICES:
                self._handle_status(STATUS_DEVICES[topic], raw_text)
            elif topic == TOPICS["temp_telemetry"]:
                payload = self._parse_json(message.payload)
                if payload:
                    self._handle_temperature(payload)
            elif topic == TOPICS["mvt_telemetry"]:
                payload = self._parse_json(message.payload)
                if payload:
                    self._handle_motion(payload)
            elif topic == TOPICS["door_telemetry"]:
                payload = self._parse_json(message.payload)
                if payload:
                    self._handle_door(payload)
            elif topic in {TOPICS["heating_state"], TOPICS["light_state"]}:
                payload = self._parse_json(message.payload)
                if payload:
                    device = "heating_room" if "heating" in topic else "room_light"
                    self._handle_control_state(device, payload)
            elif topic == TOPICS["mode"]:
                self._handle_mode(raw_text)
            elif topic == TOPICS["settings"]:
                payload = self._parse_json(message.payload)
                if payload:
                    self._handle_settings(payload)
            elif topic == TOPICS["alerts"]:
                payload = self._parse_json(message.payload)
                if payload:
                    self._handle_alert(payload)
        except Exception:
            LOGGER.exception("Failed to process MQTT message on %s", topic)

    def _handle_status(self, device_id: str, raw_text: str) -> None:
        online = raw_text.lower() == "online"
        previous = self.state.snapshot()["devices"][device_id].get("online")
        self.state.update_device(device_id, online=online, last_seen=utc_now())
        event = None
        if previous != online:
            event = self._record_event(
                "status",
                f"{device_id} est {'en ligne' if online else 'hors ligne'}",
                level="info" if online else "warning",
                device_id=device_id,
            )
        self._emit(event)

    def _handle_temperature(self, payload: dict[str, Any]) -> None:
        if not isinstance(payload.get("temperature"), (int, float)):
            return
        self.database.add_telemetry(payload)
        self.state.update_device(
            "temp_room",
            temperature=payload.get("temperature"),
            humidity=payload.get("humidity"),
            co2=payload.get("co2"),
            last_seen=str(payload.get("timestamp") or utc_now()),
        )
        self._emit()

    def _handle_motion(self, payload: dict[str, Any]) -> None:
        presence = payload.get("presence")
        if not isinstance(presence, bool):
            return
        previous = self.state.snapshot()["devices"]["mvt_couloir"].get("presence")
        timestamp = str(payload.get("timestamp") or utc_now())
        self.state.update_device(
            "mvt_couloir", presence=presence, last_seen=timestamp
        )
        event = None
        if previous != presence:
            event = self._record_event(
                "motion",
                "Présence détectée dans le couloir" if presence else "Couloir dégagé",
                device_id="mvt_couloir",
                timestamp=timestamp,
                raw=payload,
            )
        self._emit(event)

    def _handle_door(self, payload: dict[str, Any]) -> None:
        door = payload.get("door")
        auto_close = payload.get("auto_close")
        if door not in {"open", "closed"} or not isinstance(auto_close, bool):
            return
        previous = self.state.snapshot()["devices"]["door_entree"]
        timestamp = str(payload.get("timestamp") or utc_now())
        now = datetime.now(timezone.utc)
        opened_at = previous.get("opened_at")
        deadline = previous.get("auto_close_deadline")
        if door == "open":
            if previous.get("door") != "open":
                opened_at = timestamp
                deadline = None
            if auto_close and (not previous.get("auto_close") or not deadline):
                deadline = (now + timedelta(seconds=10)).isoformat().replace("+00:00", "Z")
            if not auto_close:
                deadline = None
        else:
            opened_at = None
            deadline = None
        self.state.update_device(
            "door_entree",
            door=door,
            auto_close=auto_close,
            opened_at=opened_at,
            auto_close_deadline=deadline,
            last_seen=timestamp,
        )
        event = None
        if previous.get("door") != door or previous.get("auto_close") != auto_close:
            message = (
                "Porte d’entrée ouverte" if door == "open" else "Porte d’entrée fermée"
            )
            if previous.get("door") == door:
                message = (
                    "Fermeture automatique activée"
                    if auto_close
                    else "Fermeture automatique désactivée"
                )
            event = self._record_event(
                "door", message, device_id="door_entree",
                timestamp=timestamp, raw=payload,
            )
        self._emit(event)

    def _handle_control_state(self, device_id: str, payload: dict[str, Any]) -> None:
        wanted = str(payload.get("state") or "").upper()
        if wanted not in {"ON", "OFF"}:
            return
        previous = self.state.snapshot()["devices"][device_id].get("state")
        timestamp = str(payload.get("timestamp") or utc_now())
        self.state.update_device(device_id, state=wanted, last_seen=timestamp)
        event = None
        if previous != wanted:
            label = "Chauffage" if device_id == "heating_room" else "Lumière du salon"
            event = self._record_event(
                "control",
                f"{label} : {wanted}",
                device_id=device_id,
                timestamp=timestamp,
                raw=payload,
            )
        self._emit(event)

    def _handle_mode(self, raw_text: str) -> None:
        mode = raw_text.strip().lower()
        if mode.startswith("{"):
            payload = self._parse_json(raw_text.encode("utf-8"))
            mode = str((payload or {}).get("mode") or "").lower()
        if mode not in {"presence", "absence"}:
            return
        previous = self.state.snapshot()["mode"]
        self.state.set_mode(mode)
        self.database.set_setting("mode", mode)
        event = None
        if previous != mode:
            event = self._record_event(
                "security",
                "Mode absence activé" if mode == "absence" else "Mode maison activé",
                level="warning" if mode == "absence" else "info",
                raw={"mode": mode},
            )
        self._emit(event)

    def _handle_settings(self, payload: dict[str, Any]) -> None:
        try:
            settings = {
                "temp_low": float(payload["temp_low"]),
                "temp_high": float(payload["temp_high"]),
            }
        except (KeyError, TypeError, ValueError):
            return
        self.state.set_settings(settings)
        self.database.set_setting("thresholds", settings)
        self._emit()

    def _handle_alert(self, payload: dict[str, Any]) -> None:
        level = str(payload.get("level") or "info").lower()
        message = str(payload.get("message") or "Alerte HomeIQ")
        timestamp = str(payload.get("timestamp") or utc_now())
        device_id = str(payload.get("device_id") or "platform")
        self.state.set_alert(
            {
                "active": level in {"warning", "critical"},
                "level": level,
                "message": message,
                "device_id": device_id,
                "timestamp": timestamp,
            }
        )
        event = self._record_event(
            "alert", message, level=level, device_id=device_id,
            timestamp=timestamp, raw=payload,
        )
        self._emit(event)
