"""One flat table of every fruit-per-day row across the whole study — the
data behind the Browse screen. Purely read-only: this exists so the
researcher can filter/sort/scan for label-consistency problems (a freshness
grade that improves when it shouldn't, notes that contradict their own
label, etc.) and jump straight to the real Editor to fix what they find —
this endpoint never writes anything and never "corrects" a value itself.
"""
from __future__ import annotations

from datetime import date as date_type

from fastapi import APIRouter

from app.core.config import get_config
from app.core.roots import optional_root

from app.services import excel_service
from app.services.fruit_registry_service import load_fruit_registry
from app.services.storage_day import compute_storage_day

router = APIRouter(prefix="/api/dataset", tags=["dataset"])

# Kept in one place so the Browse screen's regression flags always match
# EntryScreen/ReviewEntry's own option lists — a value outside this list
# (e.g. blank, or a typo) is simply not ranked, never guessed.
FRESHNESS_RANK = {"A": 0, "B": 1, "C": 2, "D": 3}
SPOILAGE_RANK = {"fresh": 0, "mild_decline": 1, "spoiled": 2, "severely_spoiled": 3}


def _ripeness_rank(value) -> int | None:
    """Ripeness slugs are already stored as "<N>-description" (see
    RIPENESS_STAGES in EntryScreen.jsx) — the leading number IS the rank,
    for any fruit type, so no separate per-species table is needed here."""
    if not value:
        return None
    head = str(value).split("-", 1)[0]
    return int(head) if head.isdigit() else None


@router.get("/rows")
async def dataset_rows() -> dict:
    config = get_config()
    excel_root = optional_root(config.excel_root)
    fruits = load_fruit_registry(optional_root(config.fruit_metadata_path))
    fruit_by_id = {f["fruit_id"]: f for f in fruits}

    if excel_root is None:
        return {"excel_root_configured": False, "rows": []}

    dates = excel_service.list_existing_day_files(excel_root)

    raw_rows: list[dict] = []
    for date_str in dates:
        d = date_type.fromisoformat(date_str)
        for fruit_id, row in excel_service.read_all_rows(excel_root, d).items():
            fruit = fruit_by_id.get(fruit_id, {})
            raw_rows.append({
                "fruit_id": fruit_id,
                "fruit_type": row.get("fruit_type") or fruit.get("fruit_type"),
                "session_date": date_str,
                "storage_day": compute_storage_day(config.study_start_date, d),
                "has_rgb": excel_service.modality_status(row, "rgb"),
                "has_thermal": excel_service.modality_status(row, "thermal"),
                "has_hsi": excel_service.modality_status(row, "hsi"),
                "weight_g": row.get("weight_g"),
                "freshness_grade": row.get("freshness_grade"),
                "ripeness_stage": row.get("ripeness_stage"),
                "spoilage_level": row.get("spoilage_level"),
                "texture_notes": row.get("texture_notes"),
                "incident_notes": row.get("incident_notes"),
                "defect_type": row.get("defect_type"),
                "general_notes": row.get("general_notes"),
            })

    # Regression flags: per fruit, in storage-day order, does a rank-able
    # field (freshness/spoilage/ripeness) come back BETTER than the fruit's
    # own most recent prior recorded value? That's the exact shape of most
    # of the researcher's reported problems (freshness improving, ripeness
    # dropping back a stage). This only flags a suspicious *shape* for a
    # human to go look at — it is never applied automatically and never
    # changes a value.
    by_fruit: dict[str, list[dict]] = {}
    for r in raw_rows:
        by_fruit.setdefault(r["fruit_id"], []).append(r)

    for fruit_id, rows in by_fruit.items():
        rows.sort(key=lambda r: (r["storage_day"] is None, r["storage_day"]))
        last_freshness = last_spoilage = last_ripeness = None
        for r in rows:
            flags = []
            f_rank = FRESHNESS_RANK.get(r["freshness_grade"])
            if f_rank is not None and last_freshness is not None and f_rank < last_freshness:
                flags.append("freshness_grade improved from the previous recorded day")
            if f_rank is not None:
                last_freshness = f_rank

            s_rank = SPOILAGE_RANK.get(r["spoilage_level"])
            if s_rank is not None and last_spoilage is not None and s_rank < last_spoilage:
                flags.append("spoilage_level improved from the previous recorded day")
            if s_rank is not None:
                last_spoilage = s_rank

            r_rank = _ripeness_rank(r["ripeness_stage"])
            if r_rank is not None and last_ripeness is not None and r_rank < last_ripeness:
                flags.append("ripeness_stage dropped back from the previous recorded day")
            if r_rank is not None:
                last_ripeness = r_rank

            r["flags"] = flags

    all_rows = [r for rows in by_fruit.values() for r in rows]
    all_rows.sort(key=lambda r: (r["fruit_type"] or "", r["fruit_id"], r["storage_day"] is None, r["storage_day"]))

    return {"excel_root_configured": True, "rows": all_rows}
