from functools import wraps
import math

from flask import abort, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import database as db
import mqtt_service
from config import COMMAND_TOPICS, OWNER_PASS, OWNER_USER

OWNER_HASH = generate_password_hash(OWNER_PASS)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login'))
        return view(*args, **kwargs)
    return wrapped


def _state_payload():
    return {'ok': True, 'mqtt_connected': mqtt_service.is_connected(), **db.get_state_payload()}


def register_routes(app):
    @app.route('/login', methods=['GET', 'POST'])
    def login():
        error = None
        if request.method == 'POST':
            username = request.form.get('username', '').strip()
            password = request.form.get('password', '')
            if username == OWNER_USER and check_password_hash(OWNER_HASH, password):
                session['logged_in'] = True
                return redirect(url_for('dashboard'))
            error = 'Identifiant ou mot de passe incorrect.'
        return render_template('login.html', error=error)

    @app.route('/logout')
    def logout():
        session.clear()
        return redirect(url_for('login'))

    @app.route('/')
    @login_required
    def dashboard():
        return render_template('dashboard.html', initial_state=_state_payload())

    @app.route('/api/state')
    def api_state():
        if not session.get('logged_in'):
            return jsonify({'ok': False, 'error': 'Non connecté'}), 401
        return jsonify(_state_payload())

    @app.route('/command/<device_id>', methods=['POST'])
    @login_required
    def command(device_id):
        state = request.form.get('state', '')
        if device_id == 'door_entree' and state in ('open', 'closed', 'auto_close_on', 'auto_close_off'):
            mqtt_service.publish_door_command(state)
        elif device_id in COMMAND_TOPICS and state in ('ON', 'OFF'):
            mqtt_service.publish_actuator_command(device_id, state)
        else:
            abort(400)
        return jsonify(_state_payload())

    @app.route('/mode', methods=['POST'])
    @login_required
    def mode():
        new_mode = request.form.get('mode', '')
        if new_mode not in ('presence', 'absence'):
            abort(400)
        changed = db.get_settings().get('mode') != new_mode
        db.update_setting('mode', new_mode)
        mqtt_service.publish_config()
        if changed:
            db.save_event(f'Mode changé vers {new_mode}')
            mqtt_service.apply_mode_side_effects(new_mode)
        return jsonify(_state_payload())

    @app.route('/settings', methods=['POST'])
    @login_required
    def settings():
        try:
            low = float(request.form['temp_low'].replace(',', '.'))
            high = float(request.form['temp_high'].replace(',', '.'))
        except (KeyError, ValueError):
            return jsonify({'ok': False, 'error': 'Seuils invalides : utilisez 5 à 35°C, avec au moins 0,5°C d’écart.'}), 400
        if not (math.isfinite(low) and math.isfinite(high) and 5 <= low < high <= 35 and high - low >= 0.5):
            return jsonify({'ok': False, 'error': 'Seuils invalides : utilisez 5 à 35°C, avec au moins 0,5°C d’écart.'}), 400
        current = db.get_settings()
        try:
            changed = float(current['temp_low']) != low or float(current['temp_high']) != high
        except (TypeError, ValueError):
            changed = True
        db.update_setting('temp_low', str(low))
        db.update_setting('temp_high', str(high))
        mqtt_service.publish_config()
        if changed:
            db.save_event(f'Seuils chauffage modifiés ({low}°C - {high}°C)')
        return jsonify(_state_payload())

    @app.route('/simulate/<kind>', methods=['POST'])
    @login_required
    def simulate(kind):
        if kind not in ('presence', 'absence', 'door'):
            abort(400)
        mqtt_service.publish_simulation(kind)
        return jsonify(_state_payload())
