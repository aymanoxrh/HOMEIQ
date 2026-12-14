import signal
import threading

from config import TOPICS
from devices.controls import start_control
from devices.door import start_door_sensor
from devices.movement import run_motion_sensor
from devices.temperature import run_temperature_sensor
from mqtt_client import disconnect_all
from state import stop_event


def handle_stop(signum, frame):
    print("\nArret du simulateur...", flush=True)
    stop_event.set()


def main():
    signal.signal(signal.SIGINT, handle_stop)
    signal.signal(signal.SIGTERM, handle_stop)

    # 1. Appareils evenementiels (pas de boucle while)
    start_control("heating_room", "heating", TOPICS["heating_base"])
    start_control("room_light", "light", TOPICS["light_base"])
    start_door_sensor()

    # 2. Capteurs periodiques (chacun dans son thread)
    threads = [
        threading.Thread(target=run_temperature_sensor, daemon=True),
        threading.Thread(target=run_motion_sensor, daemon=True),
    ]
    for t in threads:
        t.start()

    print("Simulateur HomeIQ demarre.", flush=True)

    # Attend le signal d'arret (Ctrl+C ou docker stop)
    while not stop_event.is_set():
        stop_event.wait(1)

    for t in threads:
        t.join(timeout=3)
    disconnect_all()
    print("Simulateur arrete proprement.", flush=True)


if __name__ == "__main__":
    main()