import threading

_shared_state = {
    "heating": "OFF",
    "light": "OFF",
}
_lock = threading.Lock()

stop_event = threading.Event()
active_clients = []


def get_state(key):
    with _lock:
        return _shared_state[key]


def set_state(key, value):
    with _lock:
        _shared_state[key] = value