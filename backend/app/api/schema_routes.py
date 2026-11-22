"""Exposes the observation schema so the frontend's form field list is
generated from the same pydantic model the backend validates against."""
from __future__ import annotations

from fastapi import APIRouter

from app.models.schemas import ManualObservation, PHOTO_FILE_COLUMNS, REAL_SCHEMA_COLUMNS, SENSOR_AUTOFILL_COLUMNS

router = APIRouter(prefix="/api/schema", tags=["schema"])

FIELD_GROUPS = {
    "Identity & session": ["fruit_id", "fruit_type", "session_date", "session_time", "storage_day", "harvest_date"],
    "Modality presence": ["has_rgb", "has_thermal", "has_hsi"],
    "Modality presence (automatic)": ["has_iot"],
    "Physical measurement": ["weight_g"],
    "Quality label": ["freshness_grade", "ripeness_stage", "spoilage_level"],
    "Notes": ["texture_notes", "incident_notes", "defect_type", "general_notes"],
    "Sensor auto-fill (read-only)": SENSOR_AUTOFILL_COLUMNS,
    "Assigned photo filenames (automatic)": PHOTO_FILE_COLUMNS,
}


@router.get("/observation")
async def observation_schema() -> dict:
    return {
        "json_schema": ManualObservation.model_json_schema(),
        "field_groups": FIELD_GROUPS,
        "real_schema_columns": REAL_SCHEMA_COLUMNS,
    }
