import json
import threading
import time

import paho.mqtt.client as mqtt

import database as db
from config import (
    COMMAND_TOPICS,
    MQTT_HOST,
    MQTT_PASS,
    MQTT_PORT,
    MQTT_USER,
    PLATFORM_TOPICS,
    SIMULATE_TOPICS,
    STATE_TOPICS,
    STATUS_TOPICS,
    TELEMETRY_TOPICS,
)

SET_TO_DEVICE = {topic: dev_id for dev_id, topic in COMMAND_TOPICS.items()}

mqtt_client = mqtt.Client(
    mqtt.CallbackAPIVersion.VERSION2,
    client_id="homeiq_dashboard",
)
mqtt_client.username_pw_set(MQTT_USER, MQTT_PASS)
mqtt_client.reconnect_delay_set(min_delay=2, max_delay=30)

_started = False
_start_lock = threading.Lock()


def is_connected() -> bool:
    return mqtt_client.is_connected()


def _parse_json(text: str):
    try:
        return json.loads(text)
    except ValueError:
        return None


def _to_float(val):
    try:
        return float(val) if val is not None else None
    except (TypeError, ValueError):
        return None


def _to_int(val):
    try:
        return int(val) if val is not None else None
    except (TypeError, ValueError):
        return None


def publish_config() -> None:
    settings = db.get_settings()
    mqtt_client.publish(PLATFORM_TOPICS["mode"], settings["mode"], qos=1, retain=True)
    mqtt_client.publish(
        PLATFORM_TOPICS["settings"], json.dumps(settings), qos=1, retain=True
    )


def publish_actuator_command(device_id: str, state: str) -> None:
    if device_id not in COMMAND_TOPICS:
        return
    db.update_device_desired(device_id, state)
    mqtt_client.publish(
        COMMAND_TOPICS[device_id], json.dumps({"state": state}), qos=1
    )
    db.save_event(f"Commande {device_id} -> {state}")


def publish_door_command(action: str) -> None:
    topic = COMMAND_TOPICS["door_entree"]
    if action in ("open", "closed"):
        db.update_device_desired("door_entree", action)
        mqtt_client.publish(topic, json.dumps({"door": action}), qos=1)
        db.save_event(f"Commande door_entree -> {action}")
    elif action == "auto_close_on":
        mqtt_client.publish(topic, json.dumps({"auto_close": True}), qos=1)
        db.save_event("Porte : Auto-Close 10s activé")
    elif action == "auto_close_off":
        mqtt_client.publish(topic, json.dumps({"auto_close": False}), qos=1)
        db.save_event("Porte : Auto-Close 10s désactivé")


def publish_simulation(kind: str) -> None:
    if kind == "presence":
        mqtt_client.publish(
            SIMULATE_TOPICS["presence"], json.dumps({"simulate": "presence"}), qos=1
        )
        db.save_event("Simulation : présence couloir")
    elif kind == "door":
        publish_door_command("open")


def _handle_status(topic: str, text: str) -> None:
    device_id = STATUS_TOPICS[topic]
    clean = text.strip().lower()
    status = "online" if clean == "online" else "offline"
    db.update_device_status(device_id, status)


def _handle_set_echo(topic: str, text: str) -> None:
    device_id = SET_TO_DEVICE[topic]
    data = _parse_json(text)
    if isinstance(data, dict):
        if device_id == "door_entree" and data.get("door") in ("open", "closed"):
            db.update_device_desired(device_id, data["door"])
        elif data.get("state") in ("ON", "OFF"):
            db.update_device_desired(device_id, data["state"])


def _handle_state(topic: str, text: str) -> None:
    device_id = STATE_TOPICS[topic]
    data = _parse_json(text)
    if isinstance(data, dict):
        state = data.get("state") or data.get("status")
    else:
        state = text.strip().upper()
    if state in ("ON", "OFF"):
        db.update_device_reported(device_id, state, last_value=state)


def _handle_platform_alert(text: str) -> None:
    data = _parse_json(text)
    if isinstance(data, dict):
        msg = data.get("message") or json.dumps(data)
    else:
        msg = text.strip()
    if msg:
        db.save_event(msg)


def _handle_telemetry(topic: str, text: str) -> None:
    device_id = TELEMETRY_TOPICS[topic]
    data = _parse_json(text)
    if not isinstance(data, dict):
        db.save_event(f"Message JSON invalide ignoré sur {topic}")
        return

    if device_id == "temp_room":
        temp = _to_float(data.get("temperature"))
        hum = _to_float(data.get("humidity"))
        co2 = _to_int(data.get("co2"))
        summary = f"{temp} °C, {hum} %, {co2} ppm"
        db.save_measurement(
            device_id, summary, temperature=temp, humidity=hum, co2=co2
        )

    elif device_id == "mvt_couloir":
        presence_bool = data.get("presence")
        presence = 1 if presence_bool is True else 0 if presence_bool is False else None
        summary = "Présence détectée" if presence == 1 else "Aucune présence"
        db.save_measurement(device_id, summary, presence=presence)

    elif device_id == "door_entree":
        prev = db.get_device("door_entree")
        prev_door = prev["reported"] if prev else None
        prev_desired = prev["desired"] if prev else None

        door = data.get("door")
        if door not in ("open", "closed"):
            return

        auto_close = bool(data.get("auto_close", False))
        mode_tag = "auto 10s" if auto_close else "manuel"
        summary = f"{door} ({mode_tag})"

        db.save_measurement(device_id, summary, door=door)

        # Synchronise desired quand la porte se referme toute seule apres 10s
        if (
            door == "closed"
            and prev_door == "open"
            and auto_close
            and prev_desired == "open"
        ):
            db.update_device_desired("door_entree", "closed")
            db.save_event("Porte fermée automatiquement (Auto-Close 10s)")


def on_mqtt_connect(client, userdata, flags, reason_code, properties) -> None:
    if reason_code.is_failure:
        print(f"[MQTT] Échec de connexion au broker (code={reason_code})", flush=True)
        return
    print(f"[MQTT] Connecté au broker (code={reason_code})", flush=True)
    client.subscribe("homeiq/#", qos=1)
    publish_config()


def on_mqtt_message(client, userdata, msg) -> None:
    topic = msg.topic
    text = msg.payload.decode(errors="ignore")

    if topic in STATUS_TOPICS:
        _handle_status(topic, text)
    elif topic in SET_TO_DEVICE:
        _handle_set_echo(topic, text)
    elif topic in STATE_TOPICS:
        _handle_state(topic, text)
    elif topic in TELEMETRY_TOPICS:
        _handle_telemetry(topic, text)
    elif topic == PLATFORM_TOPICS["alerts"]:
        _handle_platform_alert(text)
    elif topic == PLATFORM_TOPICS["mode"]:
        mode_val = text.strip().lower()
        if mode_val in ("presence", "absence") and db.get_settings().get("mode") != mode_val:
            db.update_setting("mode", mode_val)
            db.save_event(f"Mode synchronisé -> {mode_val}")


mqtt_client.on_connect = on_mqtt_connect
mqtt_client.on_message = on_mqtt_message


def _connect_loop() -> None:
    while True:
        try:
            mqtt_client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
            mqtt_client.loop_start()
            return
        except OSError as exc:
            print(f"[MQTT] En attente du broker {MQTT_HOST}:{MQTT_PORT} ({exc})...", flush=True)
            time.sleep(3)


def start_mqtt() -> None:
    global _started
    with _start_lock:
        if _started:
            return
        _started = True
        threading.Thread(target=_connect_loop, daemon=True).start()