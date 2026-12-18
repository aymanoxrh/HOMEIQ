import json
import random

from config import TOPICS
from mqtt_client import new_client, now, retry_connect
from state import get_state, stop_event


def run_temperature_sensor():
    device_id = "temp_room"
    status_topic = TOPICS["temp_status"]
    telemetry_topic = TOPICS["temp_telemetry"]

    client = new_client(device_id, status_topic)

    def on_connect(c, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            return
        c.publish(status_topic, "online", qos=1, retain=True)

    client.on_connect = on_connect
    retry_connect(client)

    #depart values 
    temperature = 18.2
    humidity = 52.0
    co2 = 580

    while not stop_event.is_set():
        heating_on = get_state("heating") == "ON"

        #hna temp kola 5s katb9a tzid wla tn9ess (bruit) bach tkon plus realiste 
        if heating_on:
            temperature += random.uniform(0.6, 1.1)
        else:
            temperature -= random.uniform(0.5, 0.9)

        temperature = round(max(14.0, min(31.5, temperature)), 1)
        humidity = round(max(35.0, min(77.0, humidity + random.uniform(-2.0, 2.0))), 1)
        co2 = int(max(420, min(1040, co2 + random.randint(-30, 30))))

        if client.is_connected():
            payload = {
                "device_id": device_id,
                "timestamp": now(),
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