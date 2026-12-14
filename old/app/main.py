from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import Cookie, Depends, FastAPI, HTTPException, Query, WebSocket
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import Settings
from .database import Database
from .home_state import HomeState
from .mqtt_service import MqttService
from .security import credentials_match, create_session_token, verify_session_token

logging.basicConfig(level=logging.INFO)
LOGGER = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
COOKIE_NAME = "homeiq_session"

settings = Settings()
database = Database(settings.db_path)
home_state = HomeState()


class ConnectionManager:
    def __init__(self) -> None:
        self.connections: set[WebSocket] = set()
        self.loop: asyncio.AbstractEventLoop | None = None

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.connections.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self.connections.discard(websocket)

    async def broadcast(self, payload: dict[str, Any]) -> None:
        dead: list[WebSocket] = []
        for websocket in list(self.connections):
            try:
                await websocket.send_json(payload)
            except Exception:
                dead.append(websocket)
        for websocket in dead:
            self.disconnect(websocket)

    def notify_from_thread(self, payload: dict[str, Any]) -> None:
        if self.loop is None or self.loop.is_closed():
            return
        self.loop.call_soon_threadsafe(
            lambda: asyncio.create_task(self.broadcast(payload))
        )


manager = ConnectionManager()
mqtt_service = MqttService(settings, database, home_state, manager.notify_from_thread)


@asynccontextmanager
async def lifespan(app: FastAPI):
    database.initialize()
    saved_mode = database.get_setting("mode")
    if saved_mode in {"presence", "absence"}:
        home_state.set_mode(saved_mode)
    saved_thresholds = database.get_setting("thresholds")
    if saved_thresholds:
        try:
            thresholds = json.loads(saved_thresholds)
            home_state.set_settings(
                {
                    "temp_low": float(thresholds["temp_low"]),
                    "temp_high": float(thresholds["temp_high"]),
                }
            )
        except Exception:
            LOGGER.warning("Ignoring invalid saved temperature thresholds")
    home_state.set_recent_events(database.events(limit=50))
    manager.loop = asyncio.get_running_loop()
    mqtt_service.start()
    try:
        yield
    finally:
        mqtt_service.stop()
        manager.loop = None


app = FastAPI(title="HomeIQ Dashboard", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def is_authenticated(token: str | None) -> bool:
    return verify_session_token(token, settings.signing_secret, settings.owner_user)


def require_auth(homeiq_session: str | None = Cookie(default=None)) -> None:
    if not is_authenticated(homeiq_session):
        raise HTTPException(status_code=401, detail="Authentification requise")


class LoginRequest(BaseModel):
    username: str
    password: str


class ControlRequest(BaseModel):
    state: Literal["ON", "OFF"]


class DoorRequest(BaseModel):
    door: Literal["open", "closed"] | None = None
    auto_close: bool | None = None


class ModeRequest(BaseModel):
    mode: Literal["presence", "absence"]


class ThresholdRequest(BaseModel):
    temp_low: float = Field(ge=5, le=30)
    temp_high: float = Field(ge=10, le=35)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "mqtt_connected": home_state.snapshot()["mqtt_connected"]}


@app.get("/")
def index(homeiq_session: str | None = Cookie(default=None)):
    if not is_authenticated(homeiq_session):
        return RedirectResponse("/login", status_code=302)
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/login")
def login_page(homeiq_session: str | None = Cookie(default=None)):
    if is_authenticated(homeiq_session):
        return RedirectResponse("/", status_code=302)
    return FileResponse(STATIC_DIR / "login.html")


@app.post("/api/login")
def login(payload: LoginRequest) -> JSONResponse:
    if not settings.owner_user or not settings.owner_pass:
        raise HTTPException(
            status_code=503,
            detail="OWNER_USER et OWNER_PASS doivent être définis dans .env",
        )
    if not credentials_match(
        payload.username, payload.password, settings.owner_user, settings.owner_pass
    ):
        raise HTTPException(status_code=401, detail="Identifiants incorrects")
    response = JSONResponse({"ok": True, "username": settings.owner_user})
    response.set_cookie(
        COOKIE_NAME,
        create_session_token(
            settings.owner_user, settings.signing_secret, settings.session_hours
        ),
        max_age=settings.session_hours * 3600,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )
    return response


@app.post("/api/logout")
def logout() -> JSONResponse:
    response = JSONResponse({"ok": True})
    response.delete_cookie(COOKIE_NAME, path="/")
    return response


@app.get("/api/me", dependencies=[Depends(require_auth)])
def me() -> dict[str, str]:
    return {"username": settings.owner_user}


@app.get("/api/state", dependencies=[Depends(require_auth)])
def state() -> dict[str, Any]:
    return {"homeState": home_state.snapshot()}


@app.get("/api/history", dependencies=[Depends(require_auth)])
def history(
    hours: float = Query(default=24, gt=0, le=24 * 30),
    limit: int = Query(default=2000, ge=1, le=10000),
) -> dict[str, Any]:
    return {"points": database.history(hours=hours, limit=limit)}


@app.get("/api/events", dependencies=[Depends(require_auth)])
def events(limit: int = Query(default=100, ge=1, le=500)) -> dict[str, Any]:
    return {"events": database.events(limit=limit)}


def ensure_published(published: bool) -> dict[str, bool]:
    if not published:
        raise HTTPException(
            status_code=503, detail="Broker MQTT indisponible, commande non envoyée"
        )
    return {"ok": True}


@app.post("/api/controls/heating", dependencies=[Depends(require_auth)])
def heating(payload: ControlRequest) -> dict[str, bool]:
    return ensure_published(mqtt_service.set_control("heating", payload.state))


@app.post("/api/controls/light", dependencies=[Depends(require_auth)])
def light(payload: ControlRequest) -> dict[str, bool]:
    return ensure_published(mqtt_service.set_control("light", payload.state))


@app.post("/api/door", dependencies=[Depends(require_auth)])
def door(payload: DoorRequest) -> dict[str, bool]:
    command = payload.model_dump(exclude_none=True)
    if not command:
        raise HTTPException(status_code=422, detail="Commande porte vide")
    return ensure_published(mqtt_service.set_door(command))


@app.post("/api/motion/simulate", dependencies=[Depends(require_auth)])
def simulate_motion() -> dict[str, bool]:
    return ensure_published(mqtt_service.simulate_presence())


@app.post("/api/mode", dependencies=[Depends(require_auth)])
def mode(payload: ModeRequest) -> dict[str, bool]:
    return ensure_published(mqtt_service.set_mode(payload.mode))


@app.post("/api/settings", dependencies=[Depends(require_auth)])
def thresholds(payload: ThresholdRequest) -> dict[str, bool]:
    if payload.temp_low >= payload.temp_high:
        raise HTTPException(
            status_code=422,
            detail="Le seuil bas doit être inférieur au seuil haut",
        )
    return ensure_published(
        mqtt_service.set_thresholds(payload.temp_low, payload.temp_high)
    )


@app.post("/api/alerts/acknowledge", dependencies=[Depends(require_auth)])
async def acknowledge_alert() -> dict[str, bool]:
    home_state.acknowledge_alert()
    await manager.broadcast(
        {"type": "state", "homeState": home_state.snapshot(), "event": None}
    )
    return {"ok": True}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    token = websocket.cookies.get(COOKIE_NAME)
    if not is_authenticated(token):
        await websocket.close(code=4401)
        return
    await manager.connect(websocket)
    try:
        await websocket.send_json(
            {"type": "state", "homeState": home_state.snapshot(), "event": None}
        )
        while True:
            message = await websocket.receive_text()
            if message == "ping":
                await websocket.send_text("pong")
    except Exception:
        pass
    finally:
        manager.disconnect(websocket)
