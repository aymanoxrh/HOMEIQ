import json

from mqtt_client import now, decode_command, new_client, retry_connect
from state import get_state, set_state


def start_control(device_id, state_etat, topic):
    status_topic = f"{topic}/status"
    set_topic = f"{topic}/set"
    state_topic = f"{topic}/state"

    client = new_client(device_id, status_topic)

    def publish_state():
        payload = {
            "device_id": device_id,
            "timestamp": now(),
            "state": get_state(state_etat),
        }
        client.publish(state_topic, json.dumps(payload), qos=1, retain=True)

    def on_connect(c, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            return
        c.subscribe(set_topic, qos=1)
        c.publish(status_topic, "online", qos=1, retain=True)
        publish_state()

    def on_message(c, userdata, msg):
        wanted = decode_command(msg.payload)
        if not wanted:
            return
        set_state(state_etat, wanted)
        print(f"{device_id} -> {wanted}", flush=True)
        publish_state()

    client.on_connect = on_connect
    client.on_message = on_message
    retry_connect(client)