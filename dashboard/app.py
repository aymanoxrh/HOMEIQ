from flask import Flask

import database as db
import mqtt_service
from config import SECRET_KEY
from routes import register_routes


def create_app() -> Flask:
    flask_app = Flask(__name__)
    flask_app.secret_key = SECRET_KEY

    db.init_db()
    mqtt_service.start_mqtt()
    register_routes(flask_app)
    return flask_app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=80)