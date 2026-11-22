from __future__ import annotations

from datetime import date as date_type

from fastapi import APIRouter

from app.core.config import get_config
from app.core.roots import optional_root
from app.services.fruit_registry_service import load_fruit_registry
from app.services.storage_day import compute_storage_day

router = APIRouter(prefix="/api/fruits", tags=["fruits"])


@router.get("")
async def list_fruits(session_date: date_type | None = None) -> list[dict]:
    config = get_config()
    fruits = load_fruit_registry(optional_root(config.fruit_metadata_path))
    if session_date is not None:
        for f in fruits:
            f["storage_day"] = compute_storage_day(config.study_start_date, session_date)
    return fruits
