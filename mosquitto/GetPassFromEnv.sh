#!/bin/sh
mosquitto_passwd -c -b /passhashe home "$MQTT_PASS"
chown mosquitto:mosquitto /passhashe
chmod 600 /passhashe
exec mosquitto -c /mosquitto/config/mosquitto.conf