"""There is no separate export pipeline in this tool — every save writes
directly into the real per-day workbook at the configured Excel root. This
just lets the operator see which dates already have a file. No download
endpoint on purpose (removed 2026-09-07, per the researcher) — a browser
download creates a second, disconnected copy on disk that invites exactly
the "which file is the real one" confusion it caused."""
from __future__ import annotations

from fastapi import APIRouter

from app.core.config import get_config
from app.core.roots import optional_root
from app.services import excel_service

router = APIRouter(prefix="/api/exports", tags=["exports"])


@router.get("/days")
async def list_days() -> dict:
    excel_root = optional_root(get_config().excel_root)
    return {"configured": excel_root is not None, "dates": excel_service.list_existing_day_files(excel_root) if excel_root else []}
