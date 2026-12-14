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
    lock = threading.Lock()
    reset_timer = None

    def cancel_timer():
        nonlocal reset_timer
        if reset_timer is not None:
            reset_timer.cancel()
            reset_timer = None

    def publish_presence(present):
        if stop_event.is_set() or not client.is_connected():
            return
        payload = {
            "device_id": device_id,
            "timestamp": now(),
            "presence": bool(present),
        }
        client.publish(telemetry_topic, json.dumps(payload), qos=1)
        print(f"presence={present}", flush=True)

    def schedule_clear(delay=15):
        nonlocal reset_timer
        with lock:
            cancel_timer()
            reset_timer = threading.Timer(delay, publish_presence, args=[False])
            reset_timer.daemon = True
            reset_timer.start()

    def on_connect(c, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            return
        c.subscribe(set_topic, qos=1)
        c.publish(status_topic, "online", qos=1, retain=True)
        publish_presence(False)
        print(f"[{device_id}] Online", flush=True)

    def on_message(c, userdata, msg):
        try:
            cmd = json.loads(msg.payload.decode("utf-8"))
            if cmd.get("simulate") == "presence":
                publish_presence(True)
                schedule_clear(15)
        except Exception:
            pass

    client.on_connect = on_connect
    client.on_message = on_message
    retry_connect(client)

    while not stop_event.is_set():
        stop_event.wait(random.uniform(12, 22))
        if stop_event.is_set():
            break
        if random.random() < 0.6:
            publish_presence(True)
            schedule_clear(10)