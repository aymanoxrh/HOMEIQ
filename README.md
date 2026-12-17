<div align="center">

# 🏠 HomeIQ — Smart Home IoT Platform

**A containerized IoT platform for real-time smart home simulation, rule-based automation, and web supervision.**

[![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)](docker-compose.yml)
[![Eclipse Mosquitto](https://img.shields.io/badge/MQTT-Mosquitto%202-3C5280?style=for-the-badge&logo=eclipsemosquitto&logoColor=white)](mosquitto/mosquitto.conf)
[![Node-RED](https://img.shields.io/badge/Automation-Node--RED%205-8F0000?style=for-the-badge&logo=nodered&logoColor=white)](NodeRed/data/flows.json)
[![Flask](https://img.shields.io/badge/Dashboard-Flask%203.1-000000?style=for-the-badge&logo=flask&logoColor=white)](dashboard/app.py)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)](simulator/main.py)
[![SQLite](https://img.shields.io/badge/Storage-SQLite%20WAL-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](dashboard/database.py)

[Video Demos](#-video-demos) •
[Architecture](#-system-architecture) •
[Automation Rules](#-automation-rules-node-red) •
[MQTT Protocol](#-mqtt-protocol--topics) •
[Getting Started](#-getting-started) •
[Demo Scenarios](#-demo-scenarios)

</div>

---

## 📌 Overview

**HomeIQ** models an end-to-end Cloud/IoT smart home stack, fully orchestrated with **Docker Compose**:

1. **Authenticated MQTT Broker (`Eclipse Mosquitto 2`)** — anonymous access disabled (`allow_anonymous false`), hashed credentials generated dynamically from `.env` at startup, and persistent storage for retained messages.
2. **Multi-Threaded IoT Simulator (`Python 3.11` / `paho-mqtt v2`)** — simulates 5 virtual devices (periodic sensors and event-driven actuators) with full **LWT (Last Will and Testament)** presence detection.
3. **Rule Engine (`Node-RED`)** — 6 organized flow groups handling heating hysteresis, motion-activated lighting, intrusion detection, LWT monitoring, and bidirectional state synchronization.
4. **Web Dashboard (`Flask` + `Gunicorn` + `SQLite WAL`)** — session-authenticated UI featuring live telemetry, **Desired vs. Reported** device state tracking, manual overrides, security/environmental banners, and persistent history.

---

## 🎬 Video Demos

> **GitHub Tip:** Drag and drop your `.mp4` recordings directly into the GitHub editor to generate native video embeds (`https://github.com/user-attachments/assets/...`), then replace the placeholders below.

### 1. Web Dashboard — Live Supervision & Control
<!-- Replace with your GitHub video link for the Dashboard demo -->
> 🎥 **[VIDEO 1 — HomeIQ Dashboard]**
>
> *Highlights:* Owner login, live climate telemetry (Temperature, Humidity, CO₂ + Avg/Min/Max stats), `Desired` vs. `Reported` state badges, manual actuator controls, **Auto-Close 10s** door toggle, and live **`INTRUSION`** security alert banner in Absence mode.
>
> ```text
https://github.com/user-attachments/assets/5154910a-f2c0-4fcd-b90d-dcf01080e7fe
> ```

### 2. Node-RED — Automation Flows & Bidirectional Sync
<!-- Replace with your GitHub video link for the Node-RED demo -->
> 🎥 **[VIDEO 2 — Node-RED Flows]**
>
> *Highlights:* Walkthrough of the 6 flow groups, heating hysteresis (with automatic `-3°C` setback in Absence mode), motion-triggered lighting, environmental threshold alerts, and instant bidirectional sync between Node-RED and the Dashboard.
>
> ```text
[https://github.com/user-attachments/assets/cdee8c3a-5adf-4227-a6cc-68b835f1b6dd](https://github.com/user-attachments/assets/cdee8c3a-5adf-4227-a6cc-68b835f1b6dd)
> ```

### 3. IoT Simulator & MQTT CLI Testing (LWT)
<!-- Replace with your GitHub video link for the Simulator / Terminal demo -->
> 🎥 **[VIDEO 3 — Python Simulator & MQTT CLI]**
>
> *Highlights:* Real-time sensor/actuator logs, manual MQTT commands via `mosquitto_pub`, live alert monitoring via `mosquitto_sub`, and instant `online` → `offline` LWT transitions when stopping the simulator container.
>
> ```text
> [ Paste GitHub video link or GIF here: ./docs/demo-simulator-cli.mp4 ]
> ```

<details>
<summary><b>4. Full End-to-End Walkthrough (Split-Screen Dashboard + Node-RED + Docker Logs)</b></summary>
<br>

<!-- Optional split-screen demo video -->
> 🎥 **[VIDEO 4 — End-to-End Walkthrough]**
>
> *Highlights:* Side-by-side view of the Web Dashboard, Node-RED editor, and container logs reacting in real time to MQTT events.
>
> ```text
> [ Paste GitHub video link here: ./docs/demo-e2e.mp4 ]
> ```

</details>

---

## 🏗 System Architecture

```mermaid
flowchart LR
    subgraph SIM["🐍 IoT Simulator (Python 3.11)"]
        T["temp_room<br/>Temp / Hum / CO₂ (5s)"]
        M["mvt_couloir<br/>Motion + Auto-Reset"]
        D["door_entree<br/>Door + Auto-Close 10s"]
        L["room_light<br/>Actuator ON/OFF"]
        H["heating_room<br/>Actuator ON/OFF"]
    end

    BROKER(("📡 Eclipse Mosquitto 2<br/>MQTT :1883<br/>Auth + Persistence + LWT"))

    subgraph NR["🔴 Node-RED (:1880)"]
        R1["Heating Hysteresis<br/>& Air Alerts"]
        R2["Motion → Light"]
        R3["Intrusion Detection"]
        R4["Config & State Sync"]
    end

    subgraph WEB["🌐 Web Dashboard (:8081)"]
        UI["Flask + Gunicorn<br/>(1 worker / 4 threads)"]
        DB[("SQLite WAL<br/>/dbase/homeiq.db")]
        UI <--> DB
    end

    SIM <-->|"Telemetry / State / Set / LWT"| BROKER
    BROKER <-->|"Events / Rules / Retained Config"| NR
    BROKER <-->|"homeiq/# (QoS 1)"| UI
```

### Key Technical Decisions

| Component | Stack | Implementation Details |
| :--- | :--- | :--- |
| **MQTT Broker** | `eclipse-mosquitto:2` | `allow_anonymous false`, password file generated at runtime via `GetPassFromEnv.sh`, persistence backed by the `mosquitto_data` volume. |
| **IoT Simulator** | `Python 3.11` + `paho-mqtt 2.1` | 5 independent MQTT clients (`homeiq_<device_id>`), daemon threads for periodic telemetry, graceful `SIGINT`/`SIGTERM` shutdown. |
| **Automation Engine** | `Node-RED` (`nodered/node-red`) | Stateful `flow` context, retained config topics (`retain: true`) for restart resilience. |
| **Web Dashboard** | `Flask 3.1` + `Gunicorn 23` | **Single worker** (`-w 1 --threads 4`) to prevent duplicate MQTT `client_id` (`homeiq_dashboard`) collisions; UI polls `/api/state` every 2 seconds. |
| **Database** | `SQLite` (`WAL` mode) | 4 tables (`devices`, `measurements`, `settings`, `events`) persisted in the `db` Docker volume. |

---

## ⚙️ Automation Rules (Node-RED)

The flows in [`NodeRed/data/flows.json`](NodeRed/data/flows.json) are organized into **6 functional groups**:

1. **Heating Hysteresis & Environmental Alerts**
   * **Hysteresis:** turns `heating_room` `ON` when $T < T_{\text{low}}$ and `OFF` when $T > T_{\text{high}}$ (defaults: `19°C` – `21°C`).
   * **Energy Saving:** in `absence` mode, effective low/high thresholds automatically drop by **`-3°C`**.
   * **Threshold Alerts (5-min cooldown):** triggers on `temperature > 30°C` (`critical`), `humidity > 75%` (`warning`), and `co2 > 1000 ppm` (`warning`).
2. **Motion-Activated Lighting**
   * In `presence` mode, corridor motion (`mvt_couloir`) turns `room_light` `ON` and turns it back `OFF` once presence clears.
   * In `absence` mode, motion events are ignored to prevent false triggers.
3. **Entry Door Security**
   * In `presence` mode: door openings emit an `info` event.
   * In `absence` mode: door openings immediately fire a `critical` alert (**`INTRUSION: porte ouverte en mode absence!`**) and display the red alert banner on the Dashboard.
   * Supports **Auto-Close 10s** on the simulator, toggleable from both the Dashboard and Node-RED.
4. **Device Health / LWT Monitoring**
   * Subscribes to `homeiq/+/+/status` to track real-time `online` / `offline` state across all 5 devices.
5. **Bidirectional Configuration Sync**
   * Mode (`presence`/`absence`) and heating thresholds (`temp_low`/`temp_high`) changed from either the Dashboard or Node-RED are published as retained messages on `homeiq/platform/#` to keep both sides in sync.
6. **Actuator State Memory**
   * Listens to `homeiq/room/+/state` and `homeiq/entree/door/set` to keep Node-RED's internal flow context aligned with actual device states.

---

## 📡 MQTT Protocol & Topics

All messages use **QoS 1** with UTC ISO-8601 timestamped **JSON** payloads.

| Device / Service | MQTT Topic | Direction | Retained | Payload Example |
| :--- | :--- | :---: | :---: | :--- |
| **Climate Sensor** | `homeiq/room/temp/telemetry` | Sim → Broker | No | `{"device_id":"temp_room","timestamp":"...","temperature":20.5,"humidity":51.2,"co2":610}` |
| **Motion Telemetry** | `homeiq/couloir/mvt/telemetry` | Sim → Broker | No | `{"device_id":"mvt_couloir","timestamp":"...","presence":true}` |
| **Motion Simulation** | `homeiq/couloir/mvt/set` | Dash → Sim | No | `{"simulate":"presence"}` |
| **Door Telemetry** | `homeiq/entree/door/telemetry` | Sim → Broker | No | `{"device_id":"door_entree","timestamp":"...","door":"open","auto_close":true}` |
| **Door Command** | `homeiq/entree/door/set` | Dash/NR → Sim | Yes | `{"door":"open","auto_close":true}` |
| **Light Command** | `homeiq/room/light/set` | Dash/NR → Sim | Yes* | `{"device_id":"room_light","timestamp":"...","state":"ON"}` |
| **Light State** | `homeiq/room/light/state` | Sim → Broker | Yes | `{"device_id":"room_light","timestamp":"...","state":"ON"}` |
| **Heating Command** | `homeiq/room/heating/set` | Dash/NR → Sim | Yes* | `{"device_id":"heating_room","timestamp":"...","state":"OFF"}` |
| **Heating State** | `homeiq/room/heating/state` | Sim → Broker | Yes | `{"device_id":"heating_room","timestamp":"...","state":"OFF"}` |
| **LWT Status (×5)** | `homeiq/<zone>/<device>/status` | Sim → Broker | Yes | `online` / `offline` |
| **Platform Mode** | `homeiq/platform/mode` | Dash ↔ NR | Yes | `presence` / `absence` |
| **Heating Thresholds** | `homeiq/platform/settings` | Dash ↔ NR | Yes | `{"mode":"presence","temp_low":"19","temp_high":"21"}` |
| **Platform Alerts** | `homeiq/platform/alerts` | NR → Dash | No | `{"device_id":"door_entree","level":"critical","message":"INTRUSION: ..."}` |

<sub>*Retained when published from the Dashboard; non-retained when published by Node-RED automation rules.</sub>

---

## 🌐 Dashboard API & Routes

| Method | Endpoint | Auth | Description |
| :---: | :--- | :---: | :--- |
| `GET` / `POST` | `/login` | No | Session authentication (`OWNER_USER` / `OWNER_PASS`). |
| `GET` | `/logout` | Yes | Clears the active user session. |
| `GET` | `/` | Yes | Main HomeIQ web dashboard UI. |
| `GET` | `/api/state` | Yes | Full JSON state snapshot (devices, latest telemetry, stats, events, active alert banner, MQTT connection status) — polled every 2 s. |
| `POST` | `/command/<device_id>` | Yes | Manual actuator commands (`ON`/`OFF` for light & heating; `open`/`closed`/`auto_close_on`/`auto_close_off` for door). |
| `POST` | `/mode` | Yes | Switches between `presence` and `absence` modes and publishes retained config to MQTT. |
| `POST` | `/settings` | Yes | Updates `temp_low` and `temp_high` thresholds (`5°C` to `35°C`, minimum `0.5°C` hysteresis gap). |
| `POST` | `/simulate/<kind>` | Yes | Triggers a simulation event (`presence`, `absence`, or `door`). |

---

## 📁 Project Structure

```text
HomeIQ/
├── docker-compose.yml              # Orchestration of all 4 services & named volumes
├── .env                            # Environment secrets (not committed)
├── mosquitto/
│   ├── mosquitto.conf              # Broker config (auth required & persistence)
│   └── GetPassFromEnv.sh           # Generates /passhashe from .env at container start
├── simulator/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── config.py                   # Broker settings & MQTT topic registry
│   ├── mqtt_client.py              # paho-mqtt v2 client factory & LWT setup
│   ├── state.py                    # Thread-safe shared actuator state
│   ├── main.py                     # Multi-threaded launcher & graceful shutdown
│   └── devices/
│       ├── temperature.py          # Temperature, humidity & CO₂ sensor (5s loop)
│       ├── movement.py             # Corridor motion sensor (random + on-demand)
│       ├── door.py                 # Entry door sensor + 10s Auto-Close timer
│       └── controls.py             # Light & heating event-driven actuators
├── NodeRed/
│   ├── Dockerfile
│   └── data/
│       ├── flows.json              # HomeIQ automation flows (6 groups)
│       └── settings.js             # Node-RED runtime configuration
└── dashboard/
    ├── Dockerfile                  # Python 3.11 + Gunicorn (-w 1 --threads 4)
    ├── requirements.txt
    ├── app.py                      # Flask app factory, SQLite & MQTT bootstrap
    ├── config.py                   # Device catalog, topics & defaults
    ├── database.py                 # SQLite WAL schema & alert banner evaluation
    ├── mqtt_service.py             # MQTT subscriptions, handlers & config sync
    ├── routes.py                   # Web views, auth & JSON API endpoints
    ├── static/style.css            # Responsive stylesheet
    └── templates/
        ├── base.html
        ├── login.html
        └── dashboard.html
```

---

## 🚀 Getting Started

### 1. Prerequisites
* [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Docker Engine + Docker Compose v2)

### 2. Configure Environment Variables
Create a `.env` file in the repository root:

```env
MQTT_USER=home
MQTT_PASS=change_this_mqtt_password
OWNER_USER=admin
OWNER_PASS=change_this_dashboard_password
```

> **Note:** `dashboard/config.py` also supports an optional `SECRET_KEY` environment variable if you pass it to the `dashboard` service in `docker-compose.yml`.

### 3. Build & Start the Stack
```bash
docker compose up --build -d
```

Verify that all 4 containers are up:
```bash
docker compose ps
```

### 4. Access the Services

| Service | URL / Address | Purpose |
| :--- | :--- | :--- |
| **HomeIQ Dashboard** | [http://localhost:8081](http://localhost:8081) | Live monitoring, controls & history |
| **Node-RED Editor** | [http://localhost:1880](http://localhost:1880) | Automation flows & debug panel |
| **MQTT Broker** | `localhost:1883` | Authenticated MQTT messaging |

---

## 🧪 Demo Scenarios

### Via the Web Dashboard (`http://localhost:8081`)
1. **Verify Live Sync:** Log in with `OWNER_USER` / `OWNER_PASS` and confirm the **MQTT connecté** badge and all 5 devices show `online`.
2. **Heating Hysteresis:** Watch `temp_room` update every 5 seconds and observe `heating_room` automatically switching `ON`/`OFF` around your configured thresholds.
3. **Motion → Light:** In `Presence` mode, click **Simuler présence** on `mvt_couloir` → `room_light` turns `ON` automatically and switches back `OFF` after 15 seconds.
4. **Auto-Close 10s:** Enable **Auto-Close 10s : ON** on `door_entree`, click **Ouvrir**, and watch the door close automatically after 10 seconds with an automatic log entry.
5. **Intrusion Alert:** Switch to **Absence** mode (the light turns off and heating thresholds drop by 3°C), then open the door → the red **`ALERTE SÉCURITÉ / INTRUSION`** banner triggers immediately.

### Via Terminal (Direct MQTT CLI)
```bash
# Subscribe to all HomeIQ topics in real time
docker compose exec broker mosquitto_sub -u "$MQTT_USER" -P "$MQTT_PASS" -t "homeiq/#" -v

# Subscribe to platform alerts only
docker compose exec broker mosquitto_sub -u "$MQTT_USER" -P "$MQTT_PASS" -t "homeiq/platform/alerts" -v

# Simulate corridor motion
docker compose exec broker mosquitto_pub -u "$MQTT_USER" -P "$MQTT_PASS" -t "homeiq/couloir/mvt/set" -m '{"simulate":"presence"}'

# Switch to Absence mode (retained)
docker compose exec broker mosquitto_pub -u "$MQTT_USER" -P "$MQTT_PASS" -r -t "homeiq/platform/mode" -m "absence"

# Open the entry door (triggers INTRUSION in Absence mode)
docker compose exec broker mosquitto_pub -u "$MQTT_USER" -P "$MQTT_PASS" -t "homeiq/entree/door/set" -m '{"door":"open"}'

# Enable 10-second Auto-Close
docker compose exec broker mosquitto_pub -u "$MQTT_USER" -P "$MQTT_PASS" -t "homeiq/entree/door/set" -m '{"auto_close":true}'

# Test LWT (all 5 devices immediately transition to "offline")
docker compose stop simulator
```

---

## 🛑 Stopping & Cleanup

```bash
# Stop all containers (preserves SQLite database and Mosquitto persistence)
docker compose down

# Stop containers and remove named volumes (full reset)
docker compose down -v
```
