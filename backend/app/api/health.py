from __future__ import annotations

from fastapi import APIRouter

from app.core.atomic_io import check_free_space_gb
from app.core.config import get_config, get_data_dir

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health() -> dict:
    config = get_config()
    free_gb = check_free_space_gb(get_data_dir())
    return {
        "status": "ok",
        "disk_free_gb": round(free_gb, 2),
        "disk_low": free_gb < config.disk_free_space_warning_gb,
        "roots_configured": {
            "rgb_photo_root": bool(config.rgb_photo_root),
            "thermal_photo_root": bool(config.thermal_photo_root),
            "hsi_photo_root": bool(config.hsi_photo_root),
            "sensor_log_root": bool(config.sensor_log_root),
            "excel_root": bool(config.excel_root),
            "fruit_metadata_path": bool(config.fruit_metadata_path),
        },
        "study_start_date": config.study_start_date,
    }
