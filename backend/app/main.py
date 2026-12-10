from contextlib import asynccontextmanager
import os

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.api import analytics, auth, buses, eta, notifications, public, routes, simulation, subsystems, traffic
from app.core.config import get_settings
from app.core.logging_config import setup_logging
from app.services.simulation_manager import sim_manager
from app.websocket.manager import ws_manager

setup_logging()
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Skip background simulation loop during unit tests unless explicitly enabled
    if os.getenv("DISABLE_BG_SIMULATOR", "0") != "1" and settings.APP_ENV != "test":
        sim_manager.start_background_loop()
    yield
    await sim_manager.stop_background_loop()


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description=(
        "Intelligent Urban Bus Tracking, Traffic Prediction, Simulation and "
        "Passenger Notification Platform for Mysuru Pilot."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(public.router)
app.include_router(buses.router)
app.include_router(routes.router)
app.include_router(traffic.router)
app.include_router(eta.router)
app.include_router(notifications.router)
app.include_router(simulation.router)
app.include_router(analytics.router)
app.include_router(subsystems.router)


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "environment": settings.APP_ENV,
        "simulation_status": sim_manager.status,
        "websocket_clients": ws_manager.active_count,
    }


@app.websocket("/ws/live")
async def websocket_live_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            # Keep connection open; allow client heartbeat pings
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text('{"event_type":"pong"}')
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)


# Serve built React web app (apps/web/dist) on same origin when present for single-URL hosting
from pathlib import Path
from fastapi import HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

_WEB_DIST = Path(__file__).resolve().parents[2] / "apps" / "web" / "dist"
if _WEB_DIST.is_dir():
    _assets_dir = _WEB_DIST / "assets"
    if _assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="web-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith(("api/", "ws/")):
            raise HTTPException(status_code=404, detail="Not Found")
        candidate = _WEB_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_WEB_DIST / "index.html"))
