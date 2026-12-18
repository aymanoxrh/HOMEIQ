import json
import math
import threading
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

import database as db
from config import (
    COMMAND_TOPICS,
    MQTT_HOST,
    MQTT_PASS,
    MQTT_PORT,
    MQTT_USER,
    PLATFORM_TOPICS,
    SIMULATE_TOPICS,
    STATE_TOPICS,
    STATUS_TOPICS,
    TELEMETRY_TOPICS,
)

# Kan9elbo COMMAND_TOPICS bach n3erfo kol topic l-ay جهاز (device) kay3oud
SET_TO_DEVICE = {topic: device_id for device_id, topic in COMMAND_TOPICS.items()}

# I3dadat dyal client MQTT
mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='homeiq_dashboard')
mqtt_client.username_pw_set(MQTT_USER, MQTT_PASS)
mqtt_client.reconnect_delay_set(min_delay=2, max_delay=30)

_started = False
_start_lock = threading.Lock()
_config_seen = set()
_config_timer = None


# Kachouf wach l-dashboard mconnecti m3a l-broker wla la
def is_connected():
    return mqtt_client.is_connected()


# Kat3tina l-weqt dyal daba b format ISO (UTC)
def _now_iso():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')


# Kat7awel text l JSON, ila kan khata katrjja3 None
def _parse_json(text):
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


# Katchecki wach l-qima raqm s7i7 (ma chi bool wla NaN)
def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


# Dala katsefet message l broker MQTT
def _publish(topic, payload, retain=False):
    body = json.dumps(payload) if isinstance(payload, dict) else payload
    info = mqtt_client.publish(topic, body, qos=1, retain=retain)
    if info.rc != mqtt.MQTT_ERR_SUCCESS:
        print(f'[MQTT] Publish failed topic={topic} rc={info.rc}', flush=True)
    return info


# Dashboard -> Node-RED: kansefeto l-mode o darajat l-7arara o kankhaliwhom retained
def publish_config():
    settings = db.get_settings()
    _publish(PLATFORM_TOPICS['mode'], settings['mode'], retain=True)
    _publish(
        PLATFORM_TOPICS['settings'],
        {'mode': settings['mode'], 'temp_low': str(settings['temp_low']), 'temp_high': str(settings['temp_high'])},
        retain=True,
    )


# F l-bdaya kanstennaw Node-RED, ila ma sefetch l-config kansefeto dyalna
def _publish_config_if_missing():
    if len(_config_seen) < 2:
        publish_config()


# Katsefet amr (ON / OFF) l chi جهاز b7al dow wla chauffage
def publish_actuator_command(device_id, state):
    if device_id not in COMMAND_TOPICS or state not in ('ON', 'OFF'):
        return
    previous = db.get_device(device_id)
    db.update_device_desired(device_id, state)
    _publish(COMMAND_TOPICS[device_id], {'device_id': device_id, 'timestamp': _now_iso(), 'state': state}, retain=True)
    if not previous or previous['desired'] != state:
        db.save_event(f'Commande {device_id} -> {state}')


# Kat7ekkem f l-bab (ftah / sedd / auto-close 10s)
def publish_door_command(action):
    settings = db.get_settings()
    auto_close = settings.get('door_auto_close') == 'true'
    device = db.get_device('door_entree')
    desired = device['desired'] if device and device['desired'] in ('open', 'closed') else 'closed'
    if action in ('open', 'closed'):
        changed = desired != action
        desired = action
        db.update_device_desired('door_entree', desired)
        _publish(COMMAND_TOPICS['door_entree'], {'door': desired, 'auto_close': auto_close}, retain=True)
        if changed:
            db.save_event(f'Commande door_entree -> {desired}')
    elif action in ('auto_close_on', 'auto_close_off'):
        new_auto_close = action == 'auto_close_on'
        changed = auto_close != new_auto_close
        auto_close = new_auto_close
        db.update_setting('door_auto_close', 'true' if auto_close else 'false')
        _publish(COMMAND_TOPICS['door_entree'], {'door': desired, 'auto_close': auto_close}, retain=True)
        if changed:
            db.save_event('Porte : Auto-Close 10s activé' if auto_close else 'Porte : Auto-Close 10s désactivé')


# Katdir simulation (test) dyal l-7araka f l-couloir wla l-bab
def publish_simulation(kind):
    if kind in ('presence', 'absence'):
        _publish(SIMULATE_TOPICS[kind], {'simulate': kind})
        db.save_event(f'Simulation : {kind} couloir')
    elif kind == 'door':
        publish_door_command('open')


# Ila tbeddel l-mode (presence / absence) chno khasso ywqa3 automatiquement
def apply_mode_side_effects(mode):
    if mode == 'absence':
        door = db.get_device('door_entree')
        if door and door['reported'] == 'open':
            db.save_event('INTRUSION: porte ouverte en mode absence!')
        publish_actuator_command('room_light', 'OFF')
    elif mode == 'presence':
        motion = db.get_device('mvt_couloir')
        if motion and motion['last_value'] == 'Présence détectée':
            publish_actuator_command('room_light', 'ON')


# --- Les fonctions li kaystqblo les messages mn MQTT o kay7etohom f SQLite ---

# Katbeddel l-status dyal l-jihaz (online / offline)
def _handle_status(topic, text):
    status = text.strip().lower()
    if status in ('online', 'offline'):
        db.update_device_status(STATUS_TOPICS[topic], status)


# Katqra les commandes li tsefeto (echo) bach tupdate l-desired state
def _handle_set_echo(topic, text):
    device_id = SET_TO_DEVICE[topic]
    data = _parse_json(text)
    if not isinstance(data, dict):
        return
    if device_id == 'door_entree':
        if data.get('door') in ('open', 'closed'):
            db.update_device_desired(device_id, data['door'])
        if isinstance(data.get('auto_close'), bool):
            db.update_setting('door_auto_close', 'true' if data['auto_close'] else 'false')
    elif data.get('state') in ('ON', 'OFF'):
        db.update_device_desired(device_id, data['state'])


# Katqra l-7ala l-7aqiqya li rjja3 l-jihaz (ON / OFF)
def _handle_state(topic, text):
    data = _parse_json(text)
    state = data.get('state') or data.get('status') if isinstance(data, dict) else text.strip()
    if isinstance(state, str) and state.upper() in ('ON', 'OFF'):
        state = state.upper()
        db.update_device_reported(STATE_TOPICS[topic], state, last_value=state)


# Katstqbel les alertes o katsejelhom f l-events
def _handle_platform_alert(text):
    data = _parse_json(text)
    if isinstance(data, dict):
        message = str(data.get('message') or json.dumps(data)).strip()
        level = str(data.get('level') or '').lower()
        device_id = data.get('device_id')
    else:
        message, level, device_id = text.strip(), '', None
    if not message:
        return
    upper = message.upper()
    if level == 'critical' and device_id == 'door_entree' and 'INTRUSION' not in upper:
        message = 'INTRUSION: ' + message
    elif level in ('warning', 'critical') and 'ALERTE' not in upper and 'INTRUSION' not in upper:
        message = 'ALERTE: ' + message
    db.save_event(message)


# Katsynchronisi l-mode (presence / absence) m3a l-platform
def _handle_platform_mode(text):
    data = _parse_json(text)
    mode = data.get('mode') if isinstance(data, dict) else text
    if not isinstance(mode, str):
        return
    mode = mode.strip().lower()
    if mode not in ('presence', 'absence'):
        return
    _config_seen.add('mode')
    if db.get_settings().get('mode') == mode:
        return
    db.update_setting('mode', mode)
    db.save_event(f'Mode synchronisé -> {mode}')
    apply_mode_side_effects(mode)


# Katsynchronisi les seuils dyal l-chauffage (temp_low o temp_high)
def _handle_platform_settings(text):
    data = _parse_json(text)
    if not isinstance(data, dict):
        return
    try:
        low = float(data['temp_low'])
        high = float(data['temp_high'])
    except (KeyError, TypeError, ValueError):
        return
    if not math.isfinite(low) or not math.isfinite(high) or low >= high:
        return
    _config_seen.add('settings')
    current = db.get_settings()
    try:
        changed = float(current['temp_low']) != low or float(current['temp_high']) != high
    except (TypeError, ValueError):
        changed = True
    if changed:
        db.update_setting('temp_low', str(low))
        db.update_setting('temp_high', str(high))
        db.save_event(f'Seuils chauffage synchronisés ({low}°C - {high}°C)')


# Katqra data dyal les capteurs (7arara, 7araka, bab) o katsejelha f DB
def _handle_telemetry(topic, text, retain=False):
    device_id = TELEMETRY_TOPICS[topic]
    data = _parse_json(text)
    if not isinstance(data, dict):
        print(f'[MQTT] Invalid JSON ignored on {topic}', flush=True)
        return
    if device_id == 'temp_room':
        temperature, humidity, co2 = data.get('temperature'), data.get('humidity'), data.get('co2')
        if not (_is_number(temperature) and _is_number(humidity) and _is_number(co2)):
            print('[MQTT] Invalid temperature telemetry ignored', flush=True)
            return
        temperature, humidity, co2 = float(temperature), float(humidity), int(round(float(co2)))
        db.save_measurement(device_id, f'{temperature} °C, {humidity} %, {co2} ppm', temperature=temperature, humidity=humidity, co2=co2)
    elif device_id == 'mvt_couloir':
        if not isinstance(data.get('presence'), bool):
            print('[MQTT] Invalid motion telemetry ignored', flush=True)
            return
        presence = 1 if data['presence'] else 0
        db.save_measurement(device_id, 'Présence détectée' if presence else 'Aucune présence', presence=presence)
    elif device_id == 'door_entree':
        door, auto_close = data.get('door'), data.get('auto_close', False)
        if door not in ('open', 'closed') or not isinstance(auto_close, bool):
            print('[MQTT] Invalid door telemetry ignored', flush=True)
            return
        previous = db.get_device('door_entree')
        previous_door = previous['reported'] if previous else None
        previous_desired = previous['desired'] if previous else None
        summary = f"{door} ({'auto 10s' if auto_close else 'manuel'})"
        if retain:
            db.update_device_reported(device_id, door, last_value=summary)
        else:
            db.save_measurement(device_id, summary, door=door)
        if door == 'closed' and previous_door == 'open' and auto_close and previous_desired == 'open':
            db.update_device_desired('door_entree', 'closed')
            db.save_event('Porte fermée automatiquement (Auto-Close 10s)')


# Mli kaytconnecta m3a l-broker, kaydir subscribe l homeiq/#
def on_mqtt_connect(client, userdata, flags, reason_code, properties):
    global _config_timer
    if reason_code.is_failure:
        print(f'[MQTT] Échec de connexion au broker (code={reason_code})', flush=True)
        return
    print(f'[MQTT] Connecté au broker (code={reason_code})', flush=True)
    _config_seen.clear()
    client.subscribe('homeiq/#', qos=1)
    if _config_timer is not None:
        _config_timer.cancel()
    _config_timer = threading.Timer(2, _publish_config_if_missing)
    _config_timer.daemon = True
    _config_timer.start()


# Mli kayt9ta3 l-connection m3a l-broker
def on_mqtt_disconnect(client, userdata, flags, reason_code, properties):
    print(f'[MQTT] Déconnecté du broker (code={reason_code})', flush=True)


# Katferreq kol message li kayji mn MQTT l l-fonction li katnasbo
def on_mqtt_message(client, userdata, msg):
    try:
        topic, text = msg.topic, msg.payload.decode(errors='ignore')
        if topic in STATUS_TOPICS:
            _handle_status(topic, text)
        elif topic in SET_TO_DEVICE:
            _handle_set_echo(topic, text)
        elif topic in STATE_TOPICS:
            _handle_state(topic, text)
        elif topic in TELEMETRY_TOPICS:
            _handle_telemetry(topic, text, retain=bool(msg.retain))
        elif topic == PLATFORM_TOPICS['alerts']:
            _handle_platform_alert(text)
        elif topic == PLATFORM_TOPICS['mode']:
            _handle_platform_mode(text)
        elif topic == PLATFORM_TOPICS['settings']:
            _handle_platform_settings(text)
    except Exception as error:
        print(f'[MQTT] Message handling error on {msg.topic}: {error}', flush=True)


mqtt_client.on_connect = on_mqtt_connect
mqtt_client.on_disconnect = on_mqtt_disconnect
mqtt_client.on_message = on_mqtt_message


# Katbqa t7awel tconnecta m3a l-broker kol 3 tawani ila kan tafi
def _connect_loop():
    while True:
        try:
            mqtt_client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
            mqtt_client.loop_start()
            return
        except OSError as error:
            print(f'[MQTT] En attente du broker {MQTT_HOST}:{MQTT_PORT} ({error})...', flush=True)
            time.sleep(3)


# Katlaunchi l-thread dyal MQTT mra we7da f l-bdaya
def start_mqtt():
    global _started
    with _start_lock:
        if _started:
            return
        _started = True
        threading.Thread(target=_connect_loop, daemon=True).start()
