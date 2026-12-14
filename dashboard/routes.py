from functools import wraps
import math

from flask import jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import database as db
import mqtt_service
from config import COMMAND_TOPICS, OWNER_PASS, OWNER_USER

OWNER_HASH = generate_password_hash(OWNER_PASS)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def register_routes(app) -> None:
    @app.route("/health")
    def health():
        return jsonify({"status": "ok", "mqtt_connected": mqtt_service.is_connected()})

    @app.route("/login", methods=["GET", "POST"])
    def login():
        error = None
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            if username == OWNER_USER and check_password_hash(OWNER_HASH, password):
                session["logged_in"] = True
                return redirect(url_for("dashboard"))
            error = "Identifiant ou mot de passe incorrect."
        return render_template("login.html", error=error)

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.route("/")
    @login_required
    def dashboard():
        data = db.get_dashboard_data()
        return render_template("dashboard.html", **data)

    @app.route("/command/<device_id>", methods=["POST"])
    @login_required
    def command(device_id):
        state = request.form.get("state", "")
        if device_id == "door_entree":
            mqtt_service.publish_door_command(state)
        elif device_id in COMMAND_TOPICS and state in ("ON", "OFF"):
            mqtt_service.publish_actuator_command(device_id, state)
        return redirect(url_for("dashboard"))

    @app.route("/mode", methods=["POST"])
    @login_required
    def mode():
        new_mode = request.form.get("mode", "")
        if new_mode in ("presence", "absence"):
            db.update_setting("mode", new_mode)
            mqtt_service.publish_config()
            db.save_event(f"Mode changé vers {new_mode}")
            if new_mode == "absence":
                mqtt_service.publish_actuator_command("room_light", "OFF")
        return redirect(url_for("dashboard"))

    @app.route("/settings", methods=["POST"])
    @login_required
    def settings():
        try:
            low = float(request.form["temp_low"].replace(",", "."))
            high = float(request.form["temp_high"].replace(",", "."))
        except (KeyError, ValueError):
            return redirect(url_for("dashboard"))

        if math.isfinite(low) and math.isfinite(high) and low < high:
            db.update_setting("temp_low", str(low))
            db.update_setting("temp_high", str(high))
            mqtt_service.publish_config()
            db.save_event(f"Seuils chauffage modifiés ({low}°C - {high}°C)")
        return redirect(url_for("dashboard"))

    @app.route("/simulate/<kind>", methods=["POST"])
    @login_required
    def simulate(kind):
        mqtt_service.publish_simulation(kind)
        return redirect(url_for("dashboard"))