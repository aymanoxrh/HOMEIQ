import os

SECRET_KEY = os.environ.get('SECRET_KEY', 'homeiq-dev-secret-change-me')
DB_PATH = os.environ.get('DB_PATH', '/dbase/homeiq.db')

OWNER_USER = os.environ.get('OWNER_USER') or os.environ.get('ADMIN_USERNAME', 'aymane')
OWNER_PASS = os.environ.get('OWNER_PASS') or os.environ.get('ADMIN_PASSWORD', 'aymane')

MQTT_HOST = os.environ.get('MQTT_HOST', 'broker')
MQTT_PORT = int(os.environ.get('MQTT_PORT', '1883'))
MQTT_USER = os.environ.get('MQTT_USER') or os.environ.get('MQTT_USERNAME', 'home')
MQTT_PASS = os.environ.get('MQTT_PASS') or os.environ.get('MQTT_PASSWORD', '')

DEVICES = [
    ('temp_room', 'Chambre', 'temperature'),
    ('room_light', 'Chambre', 'light'),
    ('heating_room', 'Chambre', 'heating'),
    ('mvt_couloir', 'Couloir', 'motion'),
    ('door_entree', 'Entrée', 'door'),
]

COMMAND_TOPICS = {
    'room_light': 'homeiq/room/light/set',
    'heating_room': 'homeiq/room/heating/set',
    'door_entree': 'homeiq/entree/door/set',
}

STATE_TOPICS = {
    'homeiq/room/light/state': 'room_light',
    'homeiq/room/heating/state': 'heating_room',
}

TELEMETRY_TOPICS = {
    'homeiq/room/temp/telemetry': 'temp_room',
    'homeiq/couloir/mvt/telemetry': 'mvt_couloir',
    'homeiq/entree/door/telemetry': 'door_entree',
}

STATUS_TOPICS = {
    'homeiq/room/temp/status': 'temp_room',
    'homeiq/room/light/status': 'room_light',
    'homeiq/room/heating/status': 'heating_room',
    'homeiq/couloir/mvt/status': 'mvt_couloir',
    'homeiq/entree/door/status': 'door_entree',
}

SIMULATE_TOPICS = {
    'presence': 'homeiq/couloir/mvt/set',
    'absence': 'homeiq/couloir/mvt/set',
    'door': 'homeiq/entree/door/set',
}

PLATFORM_TOPICS = {
    'mode': 'homeiq/platform/mode',
    'settings': 'homeiq/platform/settings',
    'alerts': 'homeiq/platform/alerts',
}

DEFAULT_SETTINGS = {
    'mode': 'presence',
    'temp_low': '19',
    'temp_high': '21',
    'door_auto_close': 'false',
}
