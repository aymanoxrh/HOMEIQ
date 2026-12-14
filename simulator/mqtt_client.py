import json
from datetime import datetime, timezone
import paho.mqtt.client as mqtt

from config import MQTT_HOST, MQTT_PORT, MQTT_USER, MQTT_PASS
from state import active_clients


def now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

#json mn nodered -> on veux selement letat d state (ON or OFF)
def decode_command(incoming):
    
    try:
        text = incoming.decode("utf-8").strip()
        if text.startswith("{"):
            data = json.loads(text)
            val = data.get("state")
        else:
            val = text
        val = str(val).strip().upper()
        return val if val in ("ON", "OFF") else None
    except Exception:
        return None


def new_client(device_id, status_topic):
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"homeiq_{device_id}",
    )
    if MQTT_USER:
        client.username_pw_set(MQTT_USER, MQTT_PASS)

    client.will_set(status_topic, "offline", qos=1, retain=True)
    client.reconnect_delay_set(min_delay=2, max_delay=30)
    active_clients.append((client, status_topic))
    return client


def retry_connect(client):
    client.connect_async(MQTT_HOST, MQTT_PORT, keepalive=60)
    client.loop_start()


def disconnect_all():
    for client, status_topic in active_clients:
        try:
            info = client.publish(status_topic, "offline", qos=1, retain=True)
            info.wait_for_publish(timeout=2)
            client.disconnect()
            client.loop_stop()
        except Exception:
            pass