from contextlib import contextmanager
from datetime import datetime, timedelta
import os
import sqlite3

from config import DB_PATH, DEFAULT_SETTINGS, DEVICES


def now_str():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


@contextmanager
def connect_db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    db_dir = os.path.dirname(DB_PATH)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    with connect_db() as conn:
        conn.execute('PRAGMA journal_mode=WAL;')
        conn.executescript('''
            CREATE TABLE IF NOT EXISTS devices (
                device_id TEXT PRIMARY KEY, room TEXT, type TEXT,
                status TEXT DEFAULT 'offline', desired TEXT DEFAULT '-',
                reported TEXT DEFAULT '-', last_value TEXT DEFAULT '-',
                last_seen TEXT DEFAULT '-'
            );
            CREATE TABLE IF NOT EXISTS measurements (
                id INTEGER PRIMARY KEY AUTOINCREMENT, device_id TEXT,
                temperature REAL, humidity REAL, co2 INTEGER,
                presence INTEGER, door TEXT, recorded_at TEXT
            );
            CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT, message TEXT, created_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_measurements_device_id
                ON measurements(device_id, id DESC);
            CREATE INDEX IF NOT EXISTS idx_events_message_created
                ON events(message, created_at DESC);
        ''')
        for device_id, room, kind in DEVICES:
            initial = 'OFF' if kind in ('light', 'heating') else 'closed' if kind == 'door' else '-'
            conn.execute(
                'INSERT OR IGNORE INTO devices VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                (device_id, room, kind, 'offline', initial, initial, '-', '-'),
            )
        for name, value in DEFAULT_SETTINGS.items():
            conn.execute('INSERT OR IGNORE INTO settings VALUES (?, ?)', (name, value))


def get_settings():
    with connect_db() as conn:
        rows = conn.execute('SELECT name, value FROM settings').fetchall()
    settings = dict(DEFAULT_SETTINGS)
    settings.update({row['name']: row['value'] for row in rows})
    return settings


def update_setting(name, value):
    with connect_db() as conn:
        conn.execute(
            'INSERT OR REPLACE INTO settings (name, value) VALUES (?, ?)',
            (name, str(value)),
        )


def save_event(message):
    try:
        with connect_db() as conn:
            conn.execute(
                'INSERT INTO events (message, created_at) VALUES (?, ?)',
                (message, now_str()),
            )
    except sqlite3.Error as error:
        print('Could not save event:', error, flush=True)


def save_event_if_new(message, seconds=60):
    try:
        with connect_db() as conn:
            row = conn.execute(
                'SELECT created_at FROM events WHERE message = ? ORDER BY id DESC LIMIT 1',
                (message,),
            ).fetchone()
            if row:
                created = datetime.strptime(row['created_at'], '%Y-%m-%d %H:%M:%S')
                if datetime.now() - created < timedelta(seconds=seconds):
                    return False
            conn.execute(
                'INSERT INTO events (message, created_at) VALUES (?, ?)',
                (message, now_str()),
            )
            return True
    except (sqlite3.Error, ValueError) as error:
        print('Could not save event:', error, flush=True)
        return False


def get_device(device_id):
    with connect_db() as conn:
        return conn.execute(
            'SELECT * FROM devices WHERE device_id = ?', (device_id,)
        ).fetchone()


def update_device_status(device_id, status):
    with connect_db() as conn:
        conn.execute(
            'UPDATE devices SET status = ?, last_seen = ? WHERE device_id = ?',
            (status, now_str(), device_id),
        )


def update_device_desired(device_id, desired):
    with connect_db() as conn:
        conn.execute(
            'UPDATE devices SET desired = ? WHERE device_id = ?',
            (desired, device_id),
        )


def update_device_reported(device_id, reported, last_value=None):
    with connect_db() as conn:
        if last_value is not None:
            conn.execute(
                'UPDATE devices SET reported = ?, last_value = ?, status = ?, last_seen = ? WHERE device_id = ?',
                (reported, last_value, 'online', now_str(), device_id),
            )
        else:
            conn.execute(
                'UPDATE devices SET reported = ?, status = ?, last_seen = ? WHERE device_id = ?',
                (reported, 'online', now_str(), device_id),
            )


def update_device_last_value(device_id, last_value):
    with connect_db() as conn:
        conn.execute(
            'UPDATE devices SET last_value = ?, status = ?, last_seen = ? WHERE device_id = ?',
            (last_value, 'online', now_str(), device_id),
        )


def save_measurement(device_id, summary, temperature=None, humidity=None, co2=None, presence=None, door=None):
    ts = now_str()
    with connect_db() as conn:
        conn.execute(
            'INSERT INTO measurements (device_id, temperature, humidity, co2, presence, door, recorded_at) VALUES (?, ?, ?, ?, ?, ?, ?)',
            (device_id, temperature, humidity, co2, presence, door, ts),
        )
        if door is not None:
            conn.execute(
                'UPDATE devices SET status = ?, reported = ?, last_value = ?, last_seen = ? WHERE device_id = ?',
                ('online', door, summary, ts, device_id),
            )
        else:
            conn.execute(
                'UPDATE devices SET status = ?, last_value = ?, last_seen = ? WHERE device_id = ?',
                ('online', summary, ts, device_id),
            )


def get_dashboard_data():
    with connect_db() as conn:
        devices = conn.execute('SELECT * FROM devices ORDER BY room, device_id').fetchall()
        latest = conn.execute(
            "SELECT * FROM measurements WHERE device_id = 'temp_room' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        history = conn.execute('SELECT * FROM measurements ORDER BY id DESC LIMIT 20').fetchall()
        events = conn.execute('SELECT * FROM events ORDER BY id DESC LIMIT 20').fetchall()
        stats = conn.execute(
            'SELECT AVG(temperature) AS avg_temp, MIN(temperature) AS min_temp, MAX(temperature) AS max_temp FROM measurements WHERE temperature IS NOT NULL'
        ).fetchone()
        setting_rows = conn.execute('SELECT name, value FROM settings').fetchall()
    settings = dict(DEFAULT_SETTINGS)
    settings.update({row['name']: row['value'] for row in setting_rows})
    door = next((d for d in devices if d['device_id'] == 'door_entree'), None)
    alert_banner = None
    if settings.get('mode') == 'absence' and door and door['reported'] == 'open':
        alert_banner = {
            'title': 'ALERTE SÉCURITÉ',
            'message': 'INTRUSION: porte ouverte en mode absence!',
            'pill': 'INTRUSION',
        }
    elif latest:
        try:
            recorded = datetime.strptime(latest['recorded_at'], '%Y-%m-%d %H:%M:%S')
            fresh = datetime.now() - recorded <= timedelta(seconds=30)
        except (TypeError, ValueError):
            fresh = False
        problems = []
        if fresh and latest['temperature'] is not None and latest['temperature'] > 30:
            problems.append(f"température {latest['temperature']} °C")
        if fresh and latest['humidity'] is not None and latest['humidity'] > 75:
            problems.append(f"humidité {latest['humidity']} %")
        if fresh and latest['co2'] is not None and latest['co2'] > 1000:
            problems.append(f"CO2 {latest['co2']} ppm")
        if problems:
            alert_banner = {
                'title': 'ALERTE ENVIRONNEMENT',
                'message': 'ALERTE: ' + ', '.join(problems),
                'pill': 'ALERTE',
            }
    return {
        'devices': devices,
        'latest': latest,
        'history': history,
        'events': events,
        'stats': stats,
        'settings': settings,
        'alert_banner': alert_banner,
    }


def _row_to_dict(row):
    return dict(row) if row is not None else None


def get_state_payload():
    data = get_dashboard_data()
    return {
        'devices': [_row_to_dict(row) for row in data['devices']],
        'latest': _row_to_dict(data['latest']),
        'history': [_row_to_dict(row) for row in data['history']],
        'events': [_row_to_dict(row) for row in data['events']],
        'stats': _row_to_dict(data['stats']),
        'settings': data['settings'],
        'alert_banner': data['alert_banner'],
    }
