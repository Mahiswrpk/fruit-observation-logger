from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import AppConfig, config_store, get_config

router = APIRouter(prefix="/api/config", tags=["config"])


class ConfigUpdate(BaseModel):
    rgb_photo_root: str | None = None
    thermal_photo_root: str | None = None
    hsi_photo_root: str | None = None
    sensor_log_root: str | None = None
    excel_root: str | None = None
    fruit_metadata_path: str | None = None
    disk_free_space_warning_gb: float | None = None
    sensor_match_window_minutes: float | None = None
    study_start_date: str | None = None


@router.get("", response_model=AppConfig)
async def read_config() -> AppConfig:
    return get_config()


@router.put("", response_model=AppConfig)
async def update_config(update: ConfigUpdate) -> AppConfig:
    changes = {k: v for k, v in update.model_dump().items() if v is not None}
    return config_store.update(**changes)


@router.get("/probe")
async def probe_path(path: str) -> dict:
    """Used by the Settings screen right after typing a folder path — shows
    what's actually there so a misconfigured path is caught immediately
    instead of failing later mid-session."""
    p = Path(path)
    if not p.exists():
        return {"exists": False, "is_dir": False, "file_count": 0, "sample": []}
    if not p.is_dir():
        return {"exists": True, "is_dir": False, "file_count": 0, "sample": []}
    entries = []
    count = 0
    for child in p.iterdir():
        count += 1
        if len(entries) < 15:
            entries.append({"name": child.name, "is_dir": child.is_dir()})
    return {"exists": True, "is_dir": True, "file_count": count, "sample": entries}
