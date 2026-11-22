"""The Dashboard grid: for a given session_date, one tile per fruit showing
what's already recorded in that date's real Excel row (if the file/row
exists yet) so the operator can see at a glance which fruits are done.
Also the day-level calendar summary (one row of counts per day, for the
Dashboard's calendar-of-cards) and a bulk field setter for the handful of
Y/N flags that are usually true/false for the whole day at once (e.g. "did
we run the HSI camera at all today") rather than fruit-by-fruit."""
from __future__ import annotations

from datetime import date as date_type, timedelta
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.core.config import get_config
from app.core.roots import optional_root
from app.services import excel_service
from app.services.excel_service import WorkbookLockedError
from app.services.fruit_registry_service import load_fruit_registry
from app.services.storage_day import compute_storage_day

router = APIRouter(prefix="/api/sessions", tags=["sessions"])

RECORDED_MARKER_COLUMNS = ("weight_g", "freshness_grade", "ripeness_stage", "spoilage_level", "general_notes")


def _is_recorded(row: Optional[dict]) -> bool:
    return row is not None and any(row.get(c) not in (None, "") for c in RECORDED_MARKER_COLUMNS)


@router.get("/{session_date}")
async def session_grid(session_date: date_type) -> dict:
    config = get_config()
    fruits = load_fruit_registry(optional_root(config.fruit_metadata_path))
    excel_root = optional_root(config.excel_root)

    tiles = []
    for f in fruits:
        row = excel_service.read_row(excel_root, session_date, f["fruit_id"]) if excel_root else None
        tiles.append({
            "fruit_id": f["fruit_id"],
            "fruit_type": f["fruit_type"],
            "storage_day": compute_storage_day(config.study_start_date, session_date),
            "has_rgb": excel_service.modality_status(row, "rgb"),
            "has_thermal": excel_service.modality_status(row, "thermal"),
            "has_hsi": excel_service.modality_status(row, "hsi"),
            "has_iot": row.get("has_iot") if row else None,
            "spoilage_level": row.get("spoilage_level") if row else None,
            "recorded": _is_recorded(row),
        })

    return {
        "session_date": session_date.isoformat(),
        "excel_root_configured": excel_root is not None,
        "workbook_exists": (excel_service.workbook_path(excel_root, session_date).exists() if excel_root else False),
        "fruits": tiles,
    }


@router.get("/calendar/summary")
async def calendar_summary(end_date: Optional[date_type] = None) -> dict:
    """One entry per day from study_start_date through end_date (default:
    today) with aggregate counts across all 12 fruits — the data behind the
    Dashboard's calendar-of-cards. Never invents a start date: an
    unconfigured study_start_date returns an empty list rather than
    guessing one."""
    config = get_config()
    if not config.study_start_date:
        return {"study_start_date": None, "excel_root_configured": False, "days": []}

    start = date_type.fromisoformat(config.study_start_date)
    end = end_date or date_type.today()
    fruits = load_fruit_registry(optional_root(config.fruit_metadata_path))
    excel_root = optional_root(config.excel_root)

    days = []
    d = start
    while d <= end:
        rows = excel_service.read_all_rows(excel_root, d) if excel_root else {}
        recorded = has_rgb = has_thermal = has_hsi = has_iot = 0
        for f in fruits:
            row = rows.get(f["fruit_id"])
            if _is_recorded(row):
                recorded += 1
            if row:
                if row.get("rgb_files"):
                    has_rgb += 1
                if row.get("thermal_files"):
                    has_thermal += 1
                if row.get("hsi_files"):
                    has_hsi += 1
                if row.get("has_iot") == "Y":
                    has_iot += 1
        days.append({
            "session_date": d.isoformat(),
            "storage_day": compute_storage_day(config.study_start_date, d),
            "workbook_exists": bool(rows) or (excel_service.workbook_path(excel_root, d).exists() if excel_root else False),
            "fruit_count": len(fruits),
            "recorded_count": recorded,
            "has_rgb_count": has_rgb,
            "has_thermal_count": has_thermal,
            "has_hsi_count": has_hsi,
            "has_iot_count": has_iot,
        })
        d += timedelta(days=1)

    return {"study_start_date": config.study_start_date, "excel_root_configured": excel_root is not None, "days": days}


BulkField = Literal["has_rgb", "has_thermal", "has_hsi", "has_iot"]


class BulkSetRequest(BaseModel):
    # Only the keys present get touched — e.g. {"has_hsi": "Y"} sets HSI for
    # every fruit that day and leaves has_thermal/has_rgb/everything else on
    # every row exactly as it was, per the same by-header-name, one-field
    # merge excel_service.upsert_row already guarantees for a normal save.
    fields: dict[BulkField, Literal["Y", "N"]]


@router.post("/{session_date}/bulk-set")
async def bulk_set(session_date: date_type, body: BulkSetRequest) -> dict:
    if not body.fields:
        raise HTTPException(400, "fields is empty — nothing to apply")

    config = get_config()
    excel_root = optional_root(config.excel_root)
    if excel_root is None:
        raise HTTPException(400, "Excel root is not configured yet — set it on the Settings screen.")

    fruits = load_fruit_registry(optional_root(config.fruit_metadata_path))
    storage_day = compute_storage_day(config.study_start_date, session_date)
    template = [{**f, "storage_day": storage_day} for f in fruits]

    updated = []
    for f in fruits:
        row_fields = {
            "fruit_id": f["fruit_id"],
            "fruit_type": f["fruit_type"],
            "session_date": session_date.isoformat(),
            "storage_day": storage_day,
            "harvest_date": f.get("harvest_date"),
            **body.fields,
        }
        try:
            excel_service.upsert_row(excel_root, session_date, f["fruit_id"], row_fields, template)
        except WorkbookLockedError as exc:
            raise HTTPException(423, str(exc))
        updated.append(f["fruit_id"])

    return {"updated_fruit_ids": updated, "fields": body.fields}
