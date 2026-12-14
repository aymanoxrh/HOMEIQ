import json
import random
import threading

from config import TOPICS
from mqtt_client import now, new_client, retry_connect
from state import stop_event


def run_motion_sensor():
    device_id = "mvt_couloir"
    status_topic = TOPICS["mvt_status"]
    telemetry_topic = TOPICS["mvt_telemetry"]
    set_topic = TOPICS["mvt_set"]

    client = new_client(device_id, status_topic)

    def publish_presence(present):
        if stop_event.is_set():
            return
        payload = {
            "device_id": device_id,
            "timestamp": now(),
            "presence": bool(present),
        }
        client.publish(telemetry_topic, json.dumps(payload), qos=1)
        print(f"presence={present}", flush=True)

    def on_connect(c, userdata, flags, reason_code, properties):
        if not reason_code.is_failure:
            c.subscribe(set_topic, qos=1)
            c.publish(status_topic, "online", qos=1, retain=True)
            print(f"[{device_id}] Online", flush=True)

    def on_message(c, userdata, msg):
        
        try:
            cmd = json.loads(msg.payload.decode("utf-8"))
            if cmd.get("simulate") == "presence":
                publish_presence(True)
                threading.Timer(15, publish_presence, args=[False]).start()
        except Exception:
            pass

    client.on_connect = on_connect
    client.on_message = on_message
    if not retry_connect(client):
        return

    publish_presence(False)
    while not stop_event.is_set():
        stop_event.wait(random.uniform(12, 22))
        if stop_event.is_set():
            break
        if random.random() < 0.6:
            publish_presence(True)
            stop_event.wait(10)
            publish_presence(False)