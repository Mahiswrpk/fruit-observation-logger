"""Internal traceability log — NOT part of the Excel schema. As of
2026-09-07 the row itself DOES carry the assigned filenames (rgb_files/
thermal_files/hsi_files, see models/schemas.py PHOTO_FILE_COLUMNS), so this
log is no longer the only record of "which file backed this row" — that's
now readable straight from the spreadsheet. What this still uniquely keeps:
the *original* source path an operator browsed and picked before it was
copied/renamed (useful if a rename convention or fruit assignment is ever
disputed), the full history across repeated saves/corrections rather than
just the latest state, and which sensor log line was matched. Append-only
JSONL; not the source of truth for anything, purely an audit trail.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import get_data_dir

LOG_PATH = get_data_dir() / "app_state" / "manual_entry_audit.jsonl"


def record_save(
    session_date: str,
    fruit_id: str,
    chosen_photo_paths: dict,
    sensor_match: dict | None,
) -> None:
    entry = {
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "session_date": session_date,
        "fruit_id": fruit_id,
        "chosen_photo_paths": chosen_photo_paths,
        "sensor_match": sensor_match,
    }
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
