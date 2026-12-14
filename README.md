# HomeIQ — Plateforme IoT de Maison Connectée

![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![MQTT](https://img.shields.io/badge/MQTT-Mosquitto-3C5280?logo=eclipsemosquitto&logoColor=white)
![Node-RED](https://img.shields.io/badge/Automation-Node--RED-8F0000?logo=nodered&logoColor=white)
![Flask](https://img.shields.io/badge/Dashboard-Flask%20%2B%20SQLite-000000?logo=flask&logoColor=white)
![Python](https://img.shields.io/badge/Simulator-Python%203.11-3776AB?logo=python&logoColor=white)

**HomeIQ** est une plateforme IoT conteneurisée qui simule, automatise et supervise une maison connectée en temps réel. L'ensemble repose sur un broker **Eclipse Mosquitto** sécurisé par authentification, un simulateur matériel multi-threads en **Python**, un moteur de règles **Node-RED**, et un **Dashboard web Flask + SQLite**.

---

## Démonstrations Vidéo

### 1. Dashboard Web & Contrôle Temps Réel
<!-- Remplacez la ligne ci-dessous en glissant-déposant votre vidéo .mp4 directement dans l'éditeur GitHub, ou en mettant le lien vers votre vidéo/GIF -->
> **[VIDÉO DASHBOARD — Insérer ici : connexion, télémétrie temps réel, contrôle lumière/chauffage/porte, Auto-Close 10s et alerte INTRUSION]**
>
> `<!-- Exemple GitHub : coller le lien https://github.com/user-attachments/assets/... -->`

### 2. Automatisations Node-RED
<!-- Glissez-déposez la vidéo des flows Node-RED ici -->
> **[VIDÉO NODE-RED — Insérer ici : flows MQTT, hystérésis chauffage, lumière automatique sur détection de mouvement, détection d'intrusion en mode Absence]**
>
> `<!-- Exemple GitHub : coller le lien https://github.com/user-attachments/assets/... -->`

### 3. Simulateur Python & Tests MQTT (Terminal)
<!-- Glissez-déposez la vidéo du terminal / mosquitto_pub ici -->
> **[VIDÉO SIMULATEUR / CLI — Insérer ici : logs temps réel des capteurs, commandes mosquitto_pub et détection Online/Offline via LWT]**
>
> `<!-- Exemple GitHub : coller le lien https://github.com/user-attachments/assets/... -->`

---

## Architecture du Système

```text
+-------------------+        MQTT (1883 / Auth)        +-------------------+
|  Simulateur IoT   | <------------------------------> |  Broker Mosquitto |
|  (Python Threads) |     Télémétrie / État / LWT      |  (Authentifié)    |
+-------------------+                                  +---------+---------+
                                                                 |
                                        +------------------------+------------------------+
                                        |                                                 |
                                        v                                                 v
                             +---------------------+                           +---------------------+
                             |      Node-RED       |                           |   Dashboard Flask   |
                             | Règles automatiques |                           |  UI + SQLite (/db)  |
                             |   (Port : 1880)     |                           |    (Port : 8081)    |
                             +---------------------+                           +---------------------+
```

### Fonctionnalités principales
* **Sécurité Broker MQTT** : accès anonyme désactivé (`allow_anonymous false`), génération dynamique du mot de passe hashé depuis `.env` au démarrage du conteneur.
* **Simulateur modulaire Python** :
  * Capteur environnemental (`temp_room`) : température, humidité et CO2 influencés par l'état du chauffage.
  * Capteur de mouvement (`mvt_couloir`) : détection manuelle/simulée avec retour automatique à `false`.
  * Porte d'entrée (`door_entree`) : contrôle manuel (`open` / `closed`) avec option **Auto-Close 10s** activable à la volée via MQTT.
  * Actionneurs événementiels (`room_light`, `heating_room`) + gestion **LWT (Last Will and Testament)** pour l'état `online` / `offline`.
* **Moteur de règles Node-RED** :
  * Chauffage automatique par hystérésis (abaissement automatique des seuils en mode `absence`).
  * Allumage automatique de la lumière sur présence dans le couloir (en mode `presence`).
  * Déclenchement d'alerte critique **`INTRUSION!`** si la porte s'ouvre en mode `absence`.
* **Dashboard Web (Flask + SQLite)** :
  * Authentification propriétaire sécurisée (`OWNER_USER` / `OWNER_PASS`).
  * Supervision en direct, badges `online`/`offline`, distinction **Desired vs Reported**.
  * Réglage des seuils de chauffage, bascule `Presence` / `Absence`, journal des événements et historique SQLite persistant (`/dbase/homeiq.db`).

---

## Structure du Projet

```text
HomeIQ/
├── .env                        # Variables d'environnement (identifiants MQTT & Dashboard)
├── docker-compose.yml          # Orchestration des 4 services + volume SQLite
├── README.md
├── mosquitto/
│   ├── mosquitto.conf          # Configuration Mosquitto (auth obligatoire)
│   └── GetPassFromEnv.sh       # Génération du fichier /passhashe depuis .env
├── simulator/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── config.py               # Configuration broker & dictionnaire des topics
│   ├── mqtt_client.py          # Client paho-mqtt v2 + LWT
│   ├── state.py                # État partagé thread-safe
│   ├── main.py                 # Point d'entrée multi-threads & gestion SIGINT/SIGTERM
│   └── devices/
│       ├── temperature.py
│       ├── movement.py
│       ├── door.py
│       └── controls.py
├── NodeRed/
│   ├── Dockerfile
│   └── data/
│       └── flows.json          # Flows d'automatisation HomeIQ
└── dashboard/
    ├── Dockerfile
    ├── requirements.txt
    ├── app.py                  # Point d'entrée Flask / Gunicorn
    ├── config.py               # Mapping des appareils & topics
    ├── database.py             # Initialisation & requêtes SQLite (mode WAL)
    ├── mqtt_service.py         # Abonnements/publications MQTT & logique d'alertes
    ├── routes.py               # Routes web, authentification & API /health
    ├── static/
    │   └── style.css
    └── templates/
        ├── base.html
        ├── login.html
        └── dashboard.html
```

---

## Topics MQTT

| Appareil / Service | Topic | Rôle / Format JSON |
| :--- | :--- | :--- |
| **Température / Air** | `homeiq/room/temp/telemetry` | `{"device_id":"temp_room","temperature":20.5,"humidity":48,"co2":520}` |
| **Mouvement Couloir** | `homeiq/couloir/mvt/telemetry` | `{"device_id":"mvt_couloir","presence":true}` |
| **Mouvement (Commande)** | `homeiq/couloir/mvt/set` | `{"simulate":"presence"}` |
| **Porte d'entrée** | `homeiq/entree/door/telemetry` | `{"device_id":"door_entree","door":"open","auto_close":true}` |
| **Porte (Commande)** | `homeiq/entree/door/set` | `{"door":"open"\|"closed"}` ou `{"auto_close":true\|false}` |
| **Chauffage** | `homeiq/room/heating/{set,state,status}` | `{"state":"ON"\|"OFF"}` / `online` \| `offline` |
| **Lumière** | `homeiq/room/light/{set,state,status}` | `{"state":"ON"\|"OFF"}` / `online` \| `offline` |
| **Statut Capteurs (LWT)** | `homeiq/<zone>/<capteur>/status` | `online` / `offline` (retained) |
| **Plateforme** | `homeiq/platform/{mode,settings,alerts}` | Mode (`presence`/`absence`), seuils (retained) & alertes |

---

## Installation & Lancement

### 1. Prérequis
* [Docker Desktop](https://www.docker.com/products/docker-desktop/) (avec Docker Compose v2)

### 2. Configurer `.env`
Créez un fichier `.env` à la racine du projet :

```env
MQTT_USER=home
MQTT_PASS=votre_mot_de_passe_mqtt
OWNER_USER=admin
OWNER_PASS=votre_mot_de_passe_dashboard
SECRET_KEY=votre_cle_secrete_flask
```

### 3. Démarrer la stack complète
```bash
docker compose up --build -d
```

Vérifier que tous les conteneurs tournent :
```bash
docker compose ps
```

### 4. Accès aux services
* **Dashboard HomeIQ** : [http://localhost:8081](http://localhost:8081)
* **Healthcheck Dashboard** : [http://localhost:8081/health](http://localhost:8081/health)
* **Interface Node-RED** : [http://localhost:1880](http://localhost:1880)
* **Broker MQTT** : `localhost:1883`

---

## Scénarios de Démonstration & Commandes CLI

### Depuis le Dashboard (`http://localhost:8081`)
1. Se connecter avec `OWNER_USER` / `OWNER_PASS` et vérifier les badges **Online**.
2. Cliquer sur **Simuler présence (Couloir)** en mode `Presence` et observer l'allumage automatique de la lumière.
3. Activer **Auto-Close 10s : ON**, cliquer sur **Ouvrir porte** et vérifier la fermeture automatique après 10 secondes.
4. Passer en mode **Absence**, ouvrir la porte et vérifier l'apparition de la bannière **ALERTE SÉCURITÉ / INTRUSION** ainsi que l'entrée dans le journal des événements.

### Depuis le terminal (tests MQTT directs)
```bash
# Simuler un mouvement dans le couloir
docker compose exec broker mosquitto_pub -u home -P "$MQTT_PASS" -t "homeiq/couloir/mvt/set" -m "{\"simulate\": \"presence\"}"

# Activer le mode Absence (retained)
docker compose exec broker mosquitto_pub -u home -P "$MQTT_PASS" -r -t "homeiq/platform/mode" -m "absence"

# Ouvrir la porte (déclenche l'alerte INTRUSION en mode Absence)
docker compose exec broker mosquitto_pub -u home -P "$MQTT_PASS" -t "homeiq/entree/door/set" -m "{\"door\": \"open\"}"

# Activer la fermeture automatique de la porte (10s)
docker compose exec broker mosquitto_pub -u home -P "$MQTT_PASS" -t "homeiq/entree/door/set" -m "{\"auto_close\": true}"

# Écouter les alertes en temps réel
docker compose exec broker mosquitto_sub -u home -P "$MQTT_PASS" -t "homeiq/platform/alerts" -v
```

---

## Arrêt

```bash
# Arrêter les services (conserve la base SQLite)
docker compose down

# Arrêter et réinitialiser les volumes
docker compose down -v
```
