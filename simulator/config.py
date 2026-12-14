import os

MQTT_HOST = os.getenv("MQTT_HOST", "broker")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER", "home")
MQTT_PASS = os.getenv("MQTT_PASS") 


TOPICS = {
    "temp_telemetry": "homeiq/room/temp/telemetry",
    "temp_status": "homeiq/room/temp/status",
    "mvt_telemetry": "homeiq/couloir/mvt/telemetry",
    "mvt_status": "homeiq/couloir/mvt/status",
    "mvt_set": "homeiq/couloir/mvt/set",
    "door_telemetry": "homeiq/entree/door/telemetry",
    "door_status": "homeiq/entree/door/status",
    "door_set": "homeiq/entree/door/set",
    "heating_base": "homeiq/room/heating",
    "light_base": "homeiq/room/light",
}