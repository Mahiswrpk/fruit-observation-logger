"""Pydantic models for the manual data-entry tool.

`ManualObservation` maps exactly to the real per-day Excel schema already in
use at EXCEL FILES/physical readings/<date>.xlsx (verified against the real
files on disk) — nothing renamed, nothing dropped, nothing added to that set
of columns. The sensor auto-fill fields are a second, clearly-separated
group that DOES get written into the same row (the study brief asked for
"columns matching section 2 + the auto-filled sensor fields + has_iot +
sensor_time_offset_minutes" — has_iot was already one of the real columns).

`spoilage_level` is the one field required to be a strict enum (it's the
primary ML classification target) — every other free-text field stays a
plain Optional[str], exactly as instructed.
"""
from __future__ import annotations

from datetime import date as date_type, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class SpoilageLevel(str, Enum):
    fresh = "fresh"
    mild_decline = "mild_decline"
    spoiled = "spoiled"
    severely_spoiled = "severely_spoiled"


class SessionTime(str, Enum):
    morning = "morning"
    evening = "evening"


class YesNo(str, Enum):
    yes = "Y"
    no = "N"


class SensorSource(str, Enum):
    scd40 = "scd40"
    bme680 = "bme680"  # only used as a fallback, and always flagged as such


# ---------------------------------------------------------------------------
# Fruit identity (from fruit_metadata_reference.xlsx)
# ---------------------------------------------------------------------------


class FruitVariety(str, Enum):
    apple = "apple"
    guava = "guava"
    banana = "banana"


# The 12 fixed specimens for this study. Used as a fallback when
# fruit_metadata_reference.xlsx isn't configured/reachable yet, and as the
# canonical fruit_id/species-order list the photo-matching logic relies on
# (see services/photo_browser_service.py — "first apple", "second apple", ...
# is this list's order, per the researcher's capture-order convention).
FALLBACK_FRUITS = [
    {"fruit_id": "A01", "fruit_type": "apple", "species_index": 1},
    {"fruit_id": "A02", "fruit_type": "apple", "species_index": 2},
    {"fruit_id": "A03", "fruit_type": "apple", "species_index": 3},
    {"fruit_id": "A04", "fruit_type": "apple", "species_index": 4},
    {"fruit_id": "G01", "fruit_type": "guava", "species_index": 1},
    {"fruit_id": "G02", "fruit_type": "guava", "species_index": 2},
    {"fruit_id": "G03", "fruit_type": "guava", "species_index": 3},
    {"fruit_id": "G04", "fruit_type": "guava", "species_index": 4},
    {"fruit_id": "B01", "fruit_type": "banana", "species_index": 1},
    {"fruit_id": "B02", "fruit_type": "banana", "species_index": 2},
    {"fruit_id": "B03", "fruit_type": "banana", "species_index": 3},
    {"fruit_id": "B04", "fruit_type": "banana", "species_index": 4},
]

# Fixed facts about THIS run of the study, established by the 2026-09-14
# external data-quality audit (see memory/dataset-realities.md) — not a
# general app feature, just what actually happened to these 12 specimens.
# Used only when this tool has to create a day file from scratch for a date
# after a species' disposal (a fallback path — the study's own
# generate_daywise_templates.py script is the normal/authoritative place a
# new day's skeleton comes from and already encodes this); apple has no
# known disposal date yet, so it's deliberately absent, never guessed.
FRUIT_DISPOSAL_DATES = {
    "banana": "2026-09-03",
    "guava": "2026-09-11",
}


# ---------------------------------------------------------------------------
# ManualObservation — one row in one day's Excel workbook
# ---------------------------------------------------------------------------

# Exact column order of the real, already-in-use per-day workbook — do not
# reorder or rename; new columns (sensor auto-fill) are appended after these,
# never interleaved, so an already-open workbook's existing columns never
# shift under a researcher's feet.
REAL_SCHEMA_COLUMNS = [
    "fruit_id", "fruit_type", "session_date", "session_time", "storage_day", "harvest_date",
    "has_rgb", "has_thermal", "has_hsi", "has_iot",
    "weight_g", "length_mm", "width_mm", "diameter_mm",
    "freshness_grade", "ripeness_stage", "spoilage_level",
    "texture_notes", "incident_notes", "defect_type", "general_notes",
]

SENSOR_AUTOFILL_COLUMNS = [
    "temperature_c", "humidity_pct", "co2_ppm", "voc_ppb", "iaq_index", "iaq_accuracy",
    "pressure_hpa", "light_lux",
    "sensor_source_temp_humidity", "sensor_matched_file", "sensor_matched_timestamp",
    "sensor_time_offset_minutes",
]

# Appended 2026-09-07: has_rgb/has_thermal/has_hsi alone (Y/N) can't answer
# "which file, exactly, backed this row" — that used to live only in the
# side JSONL audit log, which isn't part of the dataset a later pull (e.g.
# for the ML pipeline) would actually read. These three hold the real,
# already-renamed filenames assign_routes.py copied into `_renamed/` for
# this row (relative to that modality's configured root, comma-separated in
# TOP/BOTTOM/SIDE1-4 order), so the exact source image for a row is always
# recoverable straight from the spreadsheet — never fabricated: a view with
# nothing assigned just leaves it out of the list.
PHOTO_FILE_COLUMNS = ["rgb_files", "thermal_files", "hsi_files"]

ALL_COLUMNS = REAL_SCHEMA_COLUMNS + SENSOR_AUTOFILL_COLUMNS + PHOTO_FILE_COLUMNS


class ManualObservation(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    # --- Real schema (verbatim column order) ---
    fruit_id: str
    fruit_type: str
    session_date: date_type
    session_time: Optional[SessionTime] = None
    storage_day: Optional[int] = None
    harvest_date: Optional[date_type] = None

    has_rgb: Optional[YesNo] = None
    has_thermal: Optional[YesNo] = None
    has_hsi: Optional[YesNo] = None
    has_iot: Optional[YesNo] = None

    weight_g: Optional[float] = None
    length_mm: Optional[float] = None
    width_mm: Optional[float] = None
    diameter_mm: Optional[float] = None

    freshness_grade: Optional[str] = None
    ripeness_stage: Optional[str] = None
    spoilage_level: Optional[SpoilageLevel] = None

    texture_notes: Optional[str] = None
    incident_notes: Optional[str] = None
    defect_type: Optional[str] = None
    general_notes: Optional[str] = None

    # --- Sensor auto-fill (appended columns, never fabricated — see
    #     services/sensor_log_service.py) ---
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    co2_ppm: Optional[float] = None
    voc_ppb: Optional[float] = None
    iaq_index: Optional[float] = None
    iaq_accuracy: Optional[int] = None
    pressure_hpa: Optional[float] = None
    light_lux: Optional[float] = None
    sensor_source_temp_humidity: Optional[SensorSource] = None
    sensor_matched_file: Optional[str] = None
    sensor_matched_timestamp: Optional[datetime] = None
    sensor_time_offset_minutes: Optional[float] = None

    # --- Assigned photo filenames (appended columns, see PHOTO_FILE_COLUMNS
    #     above) ---
    rgb_files: Optional[str] = None
    thermal_files: Optional[str] = None
    hsi_files: Optional[str] = None

    def to_row_dict(self) -> dict:
        data = self.model_dump(mode="json")
        return {col: data.get(col) for col in ALL_COLUMNS}
