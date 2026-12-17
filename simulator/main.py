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
    # هاد الدالة كتخدم ملي كتبغي توقف السيميولاتور (بحال Ctrl+C)
    print("\nArret du simulateur...", flush=True)
    stop_event.set()


def main():
    # كيربط الإشارات ديال التوقيف مع الدالة handle_stop
    signal.signal(signal.SIGINT, handle_stop)
    signal.signal(signal.SIGTERM, handle_stop)

    # 1. الأجهزة اللي كتخدم غير ملي كتوقع شي حاجة (ما فيهاش boucle while)
    start_control("heating_room", "heating", TOPICS["heating_base"])
    start_control("room_light", "light", TOPICS["light_base"])
    start_door_sensor()

    # 2. الكابتورات اللي كتصيفط الداتا ديما (كل وحدة ف thread ديالها باش يخدمو فنفس الوقت)
    threads = [
        threading.Thread(target=run_temperature_sensor, daemon=True),
        threading.Thread(target=run_motion_sensor, daemon=True),
    ]
    for t in threads:
        t.start()

    print("Simulateur HomeIQ demarre.", flush=True)

    # كيبقى يتسنى الإشارة ديال التوقيف (Ctrl+C ولا docker stop)
    while not stop_event.is_set():
        stop_event.wait(1)

    # كيتسنى لي threads كاملين يساليو قبل ما يطفى
    for t in threads:
        t.join(timeout=3)
    
    # كيقطع الاتصال مع MQTT وكيطفي السيميولاتور بنظام
    disconnect_all()
    print("Simulateur arrete proprement.", flush=True)


if __name__ == "__main__":
    main()
