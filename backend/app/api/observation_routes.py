"""Read/write one fruit's row for one session_date in the real per-day
workbook. Save also drops an internal audit-log entry recording exactly
which photo file(s) were looked at/picked and which sensor log line was
matched — never written into the Excel itself (that schema stays exactly
as specified), purely for later traceability."""
from __future__ import annotations

from datetime import date as date_type

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.config import get_config
from app.core.roots import optional_root
from app.models.schemas import ManualObservation
from app.services import audit_log_service, excel_service
from app.services.excel_service import WorkbookLockedError
from app.services.fruit_registry_service import load_fruit_registry
from app.services.storage_day import compute_storage_day

router = APIRouter(prefix="/api/observations", tags=["observations"])


@router.get("/{session_date}/{fruit_id}")
async def get_observation(session_date: date_type, fruit_id: str) -> dict:
    config = get_config()
    excel_root = optional_root(config.excel_root)
    row = excel_service.read_row(excel_root, session_date, fruit_id) if excel_root else None

    fruits = load_fruit_registry(optional_root(config.fruit_metadata_path))
    fruit = next((f for f in fruits if f["fruit_id"] == fruit_id), None)
    if fruit is None:
        raise HTTPException(404, f"Unknown fruit_id '{fruit_id}'")

    defaults = {
        "fruit_id": fruit_id,
        "fruit_type": fruit["fruit_type"],
        "session_date": session_date.isoformat(),
        "storage_day": compute_storage_day(config.study_start_date, session_date),
        "harvest_date": fruit.get("harvest_date"),
    }
    if row:
        merged = {**defaults, **{k: v for k, v in row.items() if v not in (None, "")}}
    else:
        merged = defaults
    return {"exists": row is not None, "workbook_configured": excel_root is not None, "fields": merged}


class SaveRequest(BaseModel):
    observation: ManualObservation
    chosen_photo_paths: dict = Field(default_factory=dict)


@router.post("/{session_date}/{fruit_id}")
async def save_observation(session_date: date_type, fruit_id: str, body: SaveRequest) -> dict:
    if body.observation.fruit_id != fruit_id:
        raise HTTPException(400, "fruit_id in body doesn't match the URL")
    if body.observation.session_date != session_date:
        raise HTTPException(400, "session_date in body doesn't match the URL")

    config = get_config()
    excel_root = optional_root(config.excel_root)
    if excel_root is None:
        raise HTTPException(400, "Excel root is not configured yet — set it on the Settings screen.")

    fruits = load_fruit_registry(optional_root(config.fruit_metadata_path))
    template = [
        {**f, "storage_day": compute_storage_day(config.study_start_date, session_date)}
        for f in fruits
    ]

    try:
        saved_row = excel_service.upsert_row(
            excel_root, session_date, fruit_id, body.observation.to_row_dict(), template
        )
    except WorkbookLockedError as exc:
        raise HTTPException(423, str(exc))

    audit_log_service.record_save(
        session_date=session_date.isoformat(),
        fruit_id=fruit_id,
        chosen_photo_paths=body.chosen_photo_paths,
        sensor_match={
            "matched_file": body.observation.sensor_matched_file,
            "matched_timestamp": (
                body.observation.sensor_matched_timestamp.isoformat()
                if body.observation.sensor_matched_timestamp else None
            ),
            "offset_minutes": body.observation.sensor_time_offset_minutes,
        },
    )

    return {"saved": True, "row": saved_row}
