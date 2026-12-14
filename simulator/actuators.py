import json

from mqtt_client import now, decode_command, new_client, retry_connect
from state import get_state, set_state


def start_actuator(device_id, state_key, base_topic):
    status_topic = f"{base_topic}/status"
    set_topic = f"{base_topic}/set"
    state_topic = f"{base_topic}/state"

    client = new_client(device_id, status_topic)

    def publish_state():
        payload = {
            "device_id": device_id,
            "timestamp": now(),
            "state": get_state(state_key),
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
        wanted = decode_command(msg.payload)
        if not wanted:
            print(f"[{device_id}] Commande invalide ignoree: {msg.payload}", flush=True)
            return
        set_state(state_key, wanted)
        print(f"[ACTION] {device_id} -> {wanted}", flush=True)
        publish_state()

    client.on_connect = on_connect
    client.on_message = on_message
    retry_connect(client, device_id)