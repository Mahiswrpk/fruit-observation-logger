from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.api import (
    assign_routes,
    browse_routes,
    config_routes,
    dataset_routes,
    exports,
    fruits_routes,
    health,
    observation_routes,
    schema_routes,
    sensor_routes,
    sessions_routes,
)
from app.core.config import get_data_dir

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

DATA_SUBDIRS = ["app_state"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    data_dir = get_data_dir()
    for sub in DATA_SUBDIRS:
        (data_dir / sub).mkdir(parents=True, exist_ok=True)
    logger.info("Fruit manual-entry backend started")
    yield
    logger.info("Fruit manual-entry backend stopped")


app = FastAPI(title="Fruit Shelf-Life Study — Manual Data Entry API", lifespan=lifespan)

# Bound to the LAN in practice (see run instructions) — this just allows the
# Vite dev server / Tauri webview origins to call the API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(config_routes.router)
app.include_router(fruits_routes.router)
app.include_router(sessions_routes.router)
app.include_router(browse_routes.router)
app.include_router(assign_routes.router)
app.include_router(sensor_routes.router)
app.include_router(observation_routes.router)
app.include_router(exports.router)
app.include_router(schema_routes.router)
app.include_router(dataset_routes.router)

# Serves the built frontend (frontend/dist, produced by `npm run build`) so
# the whole app is reachable from this one process/port — what run-app.bat
# opens a browser to, instead of needing a separate `npm run dev` terminal.
# Mounted last (after every /api/* router above, so nothing here can ever
# shadow an API route) and only kicks in when a build actually exists — the
# normal dev workflow (`uvicorn app.main:app` + Vite on :5173 separately)
# keeps working unchanged if no build has been made yet.
#
# A plain StaticFiles(html=True) mount only serves index.html for the
# literal root — a direct load/refresh of a client-side route like
# /day/2026-09-01 would 404. This catch-all serves any real file that
# exists (JS/CSS/images under dist/, content-hashed so caching them is
# fine) and falls back to index.html for everything else, letting React
# Router handle it client-side. index.html itself gets a no-cache header —
# same lesson as the image-preview caching bug: its URL never changes
# (it's always "/"), so the browser must revalidate it every time rather
# than assume a rebuilt app is the same as an old cached one.
_FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"

if _FRONTEND_DIST.is_dir():
    logger.info(f"Serving built frontend from {_FRONTEND_DIST}")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_frontend(full_path: str):
        candidate = _FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_FRONTEND_DIST / "index.html", headers={"Cache-Control": "no-cache"})
else:
    logger.info(
        "No frontend build found at frontend/dist — run `npm run build` in frontend/ "
        "(or use the Vite dev server on :5173 separately for development)."
    )
