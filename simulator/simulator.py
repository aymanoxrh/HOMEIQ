import json
import os
import random
import signal
import sys
import threading
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

MQTT_HOST = os.getenv("MQTT_HOST", "broker")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER") or os.getenv("MQTT_USERNAME", "home")
MQTT_PASS = os.getenv("MQTT_PASS") or os.getenv("MQTT_PASSWORD", "")

# Etat partage entre les threads (pour lier le chauffage a la physique de temperature)
shared_state = {
    "heating": "OFF",
    "light": "OFF",
}
verrou = threading.Lock()
stop_event = threading.Event()
active_clients = []


def now_iso():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_on_off(raw_payload):
    """Accepte {"state":"ON"}, {"action":"ON"} ou simplement "ON"/"OFF"."""
    try:
        text = raw_payload.decode("utf-8").strip()
        if text.startswith("{"):
            data = json.loads(text)
            val = data.get("state") or data.get("action") or ""
        else:
            val = text
        val = str(val).strip().upper()
        return val if val in ("ON", "OFF") else None
    except Exception:
        return None


def make_client(device_id, status_topic):
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"homeiq_{device_id}")
    if MQTT_USER:
        client.username_pw_set(MQTT_USER, MQTT_PASS)
    # LWT : si l'appareil coupe brutalement, Mosquitto publie "offline" automatiquement
    client.will_set(status_topic, "offline", qos=1, retain=True)
    client.reconnect_delay_set(min_delay=2, max_delay=30)
    active_clients.append((client, status_topic))
    return client


def connect_with_retry(client, device_id):
    while not stop_event.is_set():
        try:
            client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
            client.loop_start()
            return True
        except OSError as e:
            print(f"[{device_id}] Attente du broker ({e})...", flush=True)
            stop_event.wait(3)
    return False


# ---------------------------------------------------------------------------
# ACTIONNEURS : Chauffage (homeiq/room/heating) & Lumiere (homeiq/room/light)
# ---------------------------------------------------------------------------
def start_actuator(device_id, state_key, base_topic):
    status_topic = f"{base_topic}/status"
    set_topic = f"{base_topic}/set"
    state_topic = f"{base_topic}/state"

    client = make_client(device_id, status_topic)

    def publish_state():
        with verrou:
            current = shared_state[state_key]
        payload = {
            "device_id": device_id,
            "timestamp": now_iso(),
            "state": current,
        }
        client.publish(state_topic, json.dumps(payload), qos=1, retain=True)

    def on_connect(c, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            print(f"[{device_id}] Erreur connexion: {reason_code}", flush=True)
            return
        c.subscribe(set_topic, qos=1)
        c.publish(status_topic, "online", qos=1, retain=True)
        publish_state()
        print(f"[{device_id}] Online -> ecoute sur {set_topic}", flush=True)

    def on_message(c, userdata, msg):
        wanted = parse_on_off(msg.payload)
        if not wanted:
            print(f"[{device_id}] Commande invalide ignoree: {msg.payload}", flush=True)
            return
        with verrou:
            shared_state[state_key] = wanted
        print(f"[ACTION] {device_id} -> {wanted}", flush=True)
        publish_state()

    client.on_connect = on_connect
    client.on_message = on_message
    connect_with_retry(client, device_id)


# ---------------------------------------------------------------------------
# CAPTEUR 1 : Temperature / Humidite / CO2 (homeiq/room/temp/telemetry)
# ---------------------------------------------------------------------------
def temperature_sensor():
    device_id = "temp_room"
    status_topic = "homeiq/room/temp/status"
    telemetry_topic = "homeiq/room/temp/telemetry"

    client = make_client(device_id, status_topic)

    def on_connect(c, userdata, flags, reason_code, properties):
        if not reason_code.is_failure:
            c.publish(status_topic, "online", qos=1, retain=True)
            print(f"[{device_id}] Online", flush=True)

    client.on_connect = on_connect
    if not connect_with_retry(client, device_id):
        return

    # Demarre froid (18.2C) pour declencher chauffage ON des les premieres secondes
    temperature = 18.2
    humidity = 52.0
    co2 = 580

    while not stop_event.is_set():
        with verrou:
            heating_on = shared_state["heating"] == "ON"

        # Evolution physique liee au chauffage (cycle hysteresis naturel)
        if heating_on:
            temperature += random.uniform(0.6, 1.1)
        else:
            temperature -= random.uniform(0.5, 0.9)

        temperature = round(max(14.0, min(33.0, temperature)), 1)
        humidity = round(max(35.0, min(82.0, humidity + random.uniform(-2.0, 2.0))), 1)
        co2 = int(max(420, min(1150, co2 + random.randint(-30, 40))))

        payload = {
            "device_id": device_id,
            "timestamp": now_iso(),
            "temperature": temperature,
            "humidity": humidity,
            "co2": co2,
        }
        client.publish(telemetry_topic, json.dumps(payload), qos=1)
        print(
            f"[TEMP] {temperature}C | Hum={humidity}% | CO2={co2}ppm | Chauffage={'ON' if heating_on else 'OFF'}",
            flush=True,
        )
        stop_event.wait(5)


# ---------------------------------------------------------------------------
# CAPTEUR 2 : Mouvement couloir (homeiq/couloir/mvt/telemetry)
# ---------------------------------------------------------------------------
def motion_sensor():
    device_id = "mvt_couloir"
    status_topic = "homeiq/couloir/mvt/status"
    telemetry_topic = "homeiq/couloir/mvt/telemetry"
    sim_topic = "homeiq/couloir/mvt/set"

    client = make_client(device_id, status_topic)

    def publish_presence(present):
        payload = {
            "device_id": device_id,
            "timestamp": now_iso(),
            "presence": bool(present),
        }
        client.publish(telemetry_topic, json.dumps(payload), qos=1)
        print(f"[MVT] presence={present}", flush=True)

    def on_connect(c, userdata, flags, reason_code, properties):
        if not reason_code.is_failure:
            c.subscribe(sim_topic, qos=1)
            c.publish(status_topic, "online", qos=1, retain=True)
            print(f"[{device_id}] Online", flush=True)

    def on_message(c, userdata, msg):
        # Permet de forcer une detection depuis MQTT/Dashboard : {"simulate": "presence"}
        try:
            cmd = json.loads(msg.payload.decode("utf-8"))
            if cmd.get("simulate") == "presence":
                publish_presence(True)
                threading.Timer(15, publish_presence, args=[False]).start()
        except Exception:
            pass

    client.on_connect = on_connect
    client.on_message = on_message
    if not connect_with_retry(client, device_id):
        return

    publish_presence(False)
    while not stop_event.is_set():
        stop_event.wait(random.uniform(12, 22))
        if stop_event.is_set():
            break
        if random.random() < 0.6:
            publish_presence(True)
            stop_event.wait(10)
            if not stop_event.is_set():
                publish_presence(False)


# ---------------------------------------------------------------------------
# CAPTEUR 3 : Porte d'entree (homeiq/entree/door/telemetry)
# ---------------------------------------------------------------------------
def door_sensor():
    device_id = "door_entree"
    status_topic = "homeiq/entree/door/status"
    telemetry_topic = "homeiq/entree/door/telemetry"
    sim_topic = "homeiq/entree/door/set"

    client = make_client(device_id, status_topic)

    def publish_door(door_state):
        payload = {
            "device_id": device_id,
            "timestamp": now_iso(),
            "door": door_state,
        }
        client.publish(telemetry_topic, json.dumps(payload), qos=1)
        print(f"[DOOR] door={door_state}", flush=True)

    def on_connect(c, userdata, flags, reason_code, properties):
        if not reason_code.is_failure:
            c.subscribe(sim_topic, qos=1)
            c.publish(status_topic, "online", qos=1, retain=True)
            print(f"[{device_id}] Online", flush=True)

    def on_message(c, userdata, msg):
        # Permet de forcer une ouverture en demo : {"simulate": "open"}
        try:
            cmd = json.loads(msg.payload.decode("utf-8"))
            if cmd.get("simulate") == "open":
                publish_door("open")
                threading.Timer(10, publish_door, args=["closed"]).start()
        except Exception:
            pass

    client.on_connect = on_connect
    client.on_message = on_message
    if not connect_with_retry(client, device_id):
        return

    publish_door("closed")
    while not stop_event.is_set():
        stop_event.wait(random.uniform(25, 45))
        if stop_event.is_set():
            break
        publish_door("open")
        stop_event.wait(8)
        if not stop_event.is_set():
            publish_door("closed")


# ---------------------------------------------------------------------------
# ARRET PROPRE & DEMARRAGE
# ---------------------------------------------------------------------------
def shutdown(signum, frame):
    print("\n[SIM] Arret en cours -> publication offline pour tous les appareils...", flush=True)
    stop_event.set()


if __name__ == "__main__":
    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    print(f"[HOMEIQ SIMULATOR] Demarrage vers {MQTT_HOST}:{MQTT_PORT}", flush=True)

    # 1. Actionneurs
    start_actuator("heating_room", "heating", "homeiq/room/heating")
    start_actuator("room_light", "light", "homeiq/room/light")

    # 2. Capteurs en threads paralleles
    for sensor_fn in (temperature_sensor, motion_sensor, door_sensor):
        threading.Thread(target=sensor_fn, daemon=True).start()

    # Maintien du programme jusqu'a Ctrl+C ou docker stop
    while not stop_event.is_set():
        stop_event.wait(1)

    for client, status_topic in active_clients:
        try:
            client.publish(status_topic, "offline", qos=1, retain=True)
            client.loop_stop()
            client.disconnect()
        except Exception:
            pass
    sys.exit(0)