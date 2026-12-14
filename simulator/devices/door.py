import json
import threading

from config import TOPICS
from mqtt_client import new_client, now, retry_connect
from state import stop_event


def start_door_sensor():
    device_id = "door_entree"
    status_topic = TOPICS["door_status"]
    telemetry_topic = TOPICS["door_telemetry"]
    set_topic = TOPICS["door_set"]

    client = new_client(device_id, status_topic)

    lock = threading.Lock()
    door_state = "closed"
    auto_close = False
    close_timer = None

    def cancel_timer():
        nonlocal close_timer
        if close_timer is not None:
            close_timer.cancel()
            close_timer = None

    def publish_door():
        if stop_event.is_set() or not client.is_connected():
            return
        payload = {
            "device_id": device_id,
            "timestamp": now(),
            "door": door_state,
            "auto_close": auto_close,
        }
        client.publish(telemetry_topic, json.dumps(payload), qos=1)
        print(f"door={door_state} \n auto_close={auto_close}", flush=True)

    def auto_close_door():
        nonlocal door_state, close_timer
        with lock:
            if stop_event.is_set() or not auto_close or door_state != "open":
                return
            door_state = "closed"
            close_timer = None
            publish_door()

    def schedule_auto_close():
        nonlocal close_timer
        cancel_timer()
        close_timer = threading.Timer(10, auto_close_door)
        close_timer.daemon = True
        close_timer.start()

    def on_connect(c, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            return
        c.subscribe(set_topic, qos=1)
        c.publish(status_topic, "online", qos=1, retain=True)
        with lock:
            publish_door()

    def on_message(c, userdata, msg):
        nonlocal door_state, auto_close
        try:
            cmd = json.loads(msg.payload.decode("utf-8"))
        except Exception:
            return

        with lock:
            changed = False

            # Option Auto-Close mn Dashboard: true / false
            if "auto_close" in cmd and isinstance(cmd["auto_close"], bool):
                auto_close = cmd["auto_close"]
                changed = True
                if not auto_close:
                    cancel_timer()
                elif door_state == "open":
                    schedule_auto_close()

            # Commande manuelle d l-bab: "open" / "closed"
            wanted = cmd.get("door")
            if wanted in ("open", "closed"):
                door_state = wanted
                changed = True
                if door_state == "open" and auto_close:
                    schedule_auto_close()
                else:
                    cancel_timer()

            if changed:
                publish_door()

    client.on_connect = on_connect
    client.on_message = on_message
    retry_connect(client)