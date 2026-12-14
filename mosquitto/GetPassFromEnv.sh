#!/bin/sh
set -eu
# mosquitto_passwd -c -b /passhashe "$MQTT_USER" "$MQTT_PASS"
# chown mosquitto:mosquitto /passhashe
# chmod 600 /passhashe
# exec mosquitto -c /mosquitto/config/mosquitto.conf


: "${MQTT_USER:?MQTT_USER is required}"
: "${MQTT_PASS:?MQTT_PASS is required}"
mosquitto_passwd -c -b /passhashe "$MQTT_USER" "$MQTT_PASS"
chown mosquitto:mosquitto /passhashe
chmod 600 /passhashe
mkdir -p /mosquitto/data
chown mosquitto:mosquitto /mosquitto/data
exec mosquitto -c /mosquitto/config/mosquitto.conf