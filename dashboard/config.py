import os

# الساروت السري ديال التطبيق والمسار فين كاينة قاعدة البيانات (Database)
SECRET_KEY = os.environ.get('SECRET_KEY', 'AYMANERAHHAOUI@LHAOUCHIMED')
DB_PATH = os.environ.get('DB_PATH', '/dbase/homeiq.db')

# معلومات الدخول ديال مول الدار (Owner)
OWNER_USER = os.environ.get('OWNER_USER')
OWNER_PASS = os.environ.get('OWNER_PASS')

# إعدادات الاتصال مع سيرفر MQTT (الـ broker)
MQTT_HOST = os.environ.get('MQTT_HOST', 'broker')
MQTT_PORT = int(os.environ.get('MQTT_PORT', '1883'))
MQTT_USER = os.environ.get('MQTT_USER')
MQTT_PASS = os.environ.get('MQTT_PASS')

# الليستة ديال الأجهزة اللي عندنا فالدار، كل جهاز بالسمية ديالو والبيت فين كاين والنوع ديالو
DEVICES = [
    ('temp_room', 'Chambre', 'temperature'),
    ('room_light', 'Chambre', 'light'),
    ('heating_room', 'Chambre', 'heating'),
    ('mvt_couloir', 'Couloir', 'motion'),
    ('door_entree', 'Entrée', 'door'),
]

# الروابط (topics) اللي كنصيفطو ليهم الأوامر باش نشعلو ولا نطفيو الأجهزة
COMMAND_TOPICS = {
    'room_light': 'homeiq/room/light/set',
    'heating_room': 'homeiq/room/heating/set',
    'door_entree': 'homeiq/entree/door/set',
}

# الروابط اللي كتخبرنا واش الضو ولا الشوفاج شاعل ولا طافي
STATE_TOPICS = {
    'homeiq/room/light/state': 'room_light',
    'homeiq/room/heating/state': 'heating_room',
}

# الروابط اللي كتوصلنا منها الداتا ديال الكابتورات (الحرارة، الحركة، والباب)
TELEMETRY_TOPICS = {
    'homeiq/room/temp/telemetry': 'temp_room',
    'homeiq/couloir/mvt/telemetry': 'mvt_couloir',
    'homeiq/entree/door/telemetry': 'door_entree',
}

# الروابط اللي كتعطينا حالة الاتصال ديال كل جهاز (واش خدام/Online ولا لا)
STATUS_TOPICS = {
    'homeiq/room/temp/status': 'temp_room',
    'homeiq/room/light/status': 'room_light',
    'homeiq/room/heating/status': 'heating_room',
    'homeiq/couloir/mvt/status': 'mvt_couloir',
    'homeiq/entree/door/status': 'door_entree',
}

# الروابط اللي كنستعملوهم فاش كنبغيو نديرو تيست (محاكاة) للحركة ولا الباب
SIMULATE_TOPICS = {
    'presence': 'homeiq/couloir/mvt/set',
    'absence': 'homeiq/couloir/mvt/set',
    'door': 'homeiq/entree/door/set',
}

# الروابط العامة ديال المنصة (الوضع، الإعدادات، والتنبيهات)
PLATFORM_TOPICS = {
    'mode': 'homeiq/platform/mode',
    'settings': 'homeiq/platform/settings',
    'alerts': 'homeiq/platform/alerts',
}

# الإعدادات الافتراضية اللي كيبدا بيها السيسطيم
DEFAULT_SETTINGS = {
    'mode': 'presence',
    'temp_low': '19',
    'temp_high': '21',
    'door_auto_close': 'false',
}
