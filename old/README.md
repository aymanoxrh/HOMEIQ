# HomeIQ Dashboard

Service web de supervision HomeIQ : FastAPI, MQTT (paho-mqtt v2), SQLite et WebSocket temps réel.

## Lancement

Depuis la racine du projet HomeIQ :

```bash
docker compose up --build -d
```

Pour reconstruire uniquement le dashboard et son broker :

```bash
docker compose up --build -d dashboard
```

Puis ouvrir http://localhost:8081 et se connecter avec `OWNER_USER` / `OWNER_PASS` définis dans `.env`.

Vérifications utiles :

```bash
docker compose ps
curl http://localhost:8081/health
docker compose logs -f dashboard
```

## Architecture

- `app/main.py` : routes FastAPI, authentification par cookie signé, API REST et WebSocket `/ws`.
- `app/mqtt_service.py` : abonnements et publications MQTT alignés sur le simulateur et Node-RED.
- `app/home_state.py` : état global unifié `homeState`, réutilisable par une future vue 3D.
- `app/database.py` : historique des mesures, journal des événements et réglages dans SQLite.
- `app/static/` : frontend modulaire HTML/CSS/JavaScript, sans étape de build.

La base SQLite est stockée dans `/dbase/homeiq.db`, monté sur le volume Docker `db` par le `docker-compose.yml` existant.

## Topics utilisés

- Température : `homeiq/room/temp/telemetry`, `homeiq/room/temp/status`
- Mouvement : `homeiq/couloir/mvt/telemetry`, `homeiq/couloir/mvt/status`, `homeiq/couloir/mvt/set`
- Porte : `homeiq/entree/door/telemetry`, `homeiq/entree/door/status`, `homeiq/entree/door/set`
- Chauffage : `homeiq/room/heating/state`, `homeiq/room/heating/status`, `homeiq/room/heating/set`
- Lumière : `homeiq/room/light/state`, `homeiq/room/light/status`, `homeiq/room/light/set`
- Plateforme Node-RED : `homeiq/platform/mode`, `homeiq/platform/settings`, `homeiq/platform/alerts`

Le mode (`presence` / `absence`) et les seuils de température sont publiés en retained afin que Node-RED les récupère après un redémarrage.

## Scénario de démonstration

1. Se connecter au dashboard.
2. Vérifier les badges Online et l’arrivée des mesures de température.
3. Simuler une présence dans le couloir et observer la lumière en mode Maison.
4. Activer la fermeture auto, ouvrir la porte et vérifier le compte à rebours de 10 secondes.
5. Passer en mode Absence, ouvrir la porte et vérifier la bannière `INTRUSION!` ainsi que le journal des événements.

## Digital Twin 3D

Le dashboard intègre une maison 3D procédurale Three.js synchronisée avec le même WebSocket `/ws` et l’état global `homeState` que le panneau de contrôle. Three.js et OrbitControls sont vendorisés dans `app/static/vendor/` : aucun CDN, modèle `.glb` ou asset externe n’est requis pendant la soutenance.

Fonctionnalités : vue split-screen, plein écran 3D avec mini-HUD, raccourcis caméra Chambre / Couloir / Entrée, toit semi-transparent masquable, lumière et chauffage animés, badge température/humidité/CO₂, avatar de présence dans le couloir, porte sur charnière avec compte à rebours d’auto-close, LEDs LWT et gyrophare rouge en cas d’intrusion. Cliquer sur la lampe, le radiateur ou la porte dans la scène envoie la même commande que les boutons du dashboard.

Modules 3D : `app/static/js/3d/scene.js`, `houseBuilder.js`, `devices3D.js` et `syncState.js`.
