"""Sensor auto-fill preview — runs the matching + sourcing rules and returns
the result for the operator to see (matched file, timestamp, offset,
candidates considered) before it's written into an observation. Read-only;
nothing is saved here."""
from __future__ import annotations

from datetime import date as date_type, datetime

from fastapi import APIRouter, HTTPException

from app.core.config import get_config
from app.core.roots import optional_root
from app.services import sensor_log_service as sls

router = APIRouter(prefix="/api/sensor", tags=["sensor"])


@router.get("/match")
async def match(session_date: date_type, target_time: datetime) -> dict:
    config = get_config()
    root = optional_root(config.sensor_log_root)
    if root is None:
        raise HTTPException(400, "Sensor log root is not configured yet — set it on the Settings screen.")

    result = sls.find_nearest_reading(root, session_date, target_time, config.sensor_match_window_minutes)

    if result.no_data_for_date:
        return {
            "has_match": False,
            "no_data_for_date": True,
            "reason": "No sensor log files found for this date — has_iot should be left N, sensor fields blank.",
        }

    fields = sls.apply_sourcing_rules(result.reading)
    return {
        "has_match": True,
        "no_data_for_date": False,
        "within_window": result.within_window,
        "delta_minutes": result.delta_minutes,
        "matched_timestamp": result.reading.timestamp.isoformat(),
        "matched_file": result.reading.source_file,
        "candidates_considered": result.candidates_considered,
        "files_considered": result.files_considered,
        "fields": fields,
        "requires_confirmation": not result.within_window,
        # Nearby readings (not just the single closest) so the operator can
        # sanity-check and pick the plausible one by eye — no capture in
        # this workflow has an exactly-synced sensor reading, so "closest
        # in time" is a starting point, not gospel (see study brief: choose
        # the CO2 reading wisely, chamber-opening events cause spikes).
        "nearby": [
            {
                "delta_minutes": delta,
                "within_window": abs(delta) <= config.sensor_match_window_minutes,
                "timestamp": reading.timestamp.isoformat(),
                "source_file": reading.source_file,
                "fields": sls.apply_sourcing_rules(reading),
            }
            for reading, delta in (result.nearby or [])
        ],
    }
