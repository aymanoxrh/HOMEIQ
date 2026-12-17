from flask import Flask

# استيراد الملفات ديالنا (قاعدة البيانات، خدمة MQTT، الإعدادات، والروابط)
import database as db
import mqtt_service
from config import SECRET_KEY
from routes import register_routes


# دالة كتقاد وتشغل التطبيق ديال Flask
def create_app() -> Flask:
    flask_app = Flask(__name__)
    # كنربطو الساروت السري باش نأمنو الـ sessions
    flask_app.secret_key = SECRET_KEY

    # كنبداو قاعدة البيانات (Database)
    db.init_db()
    # كنطلقو الاتصال مع سيرفر MQTT باش نجيبو الداتا
    mqtt_service.start_mqtt()
    # كنسجلو كاع الصفحات والروابط ديال الـ Dashboard
    register_routes(flask_app)
    return flask_app


# كنعيطو للدالة باش يتكريا التطبيق
app = create_app()

# إلا شغلنا هاد الملف نيشان، غيتطلق السيرفر على البور 80
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=80)
