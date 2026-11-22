"""Parses real ESP32 sensor logs and matches a reading to a capture moment.

Two on-disk formats, per the study brief — inspect what's actually present
rather than assume:

  (a) Raw serial dumps: `serial_YYYYMMDD_HHMMSS.txt`, each line
      `HH:MM:SS.mmm <millis>,<14 comma-separated values>`, no header.
      Confirmed against the real files on disk. Column order for the 14
      values (confirmed against the researcher's BME680-vs-SCD40 bias note
      and the firmware's soil dry-calibration constant, 2026-09-04):
        1 temperature_c (SCD40)      8  bsec_eco2_ppm (never used for CO2)
        2 humidity_pct (SCD40)       9  scd40_co2_ppm  (the real CO2 value)
        3 pressure_hpa               10 light_lux
        4 gas_kohm                   11 soil_raw       (ignored — not used
        5 iaq                                           in this project)
        6 iaq_accuracy               12 soil_moisture_pct (ignored, same)
        7 voc_ppm                    13 bme680_temperature_c
                                      14 bme680_humidity_pct

  (b) A headered CSV with explicit columns (Date, Time, Temperature_C, ...,
      BME680_Temperature_C, BME680_Humidity_Percent). Not seen on disk yet
      during this build, but parsed the same way if it ever appears.

Known failure modes handled without crashing: 0-byte files, a single line
before a disconnect, duplicate files with identical content (deduped by
SHA-256 before parsing so a reconnect-retry file never double-counts).
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import date as date_type, datetime, time as time_type
from pathlib import Path
from typing import Optional

RAW_LINE_RE = re.compile(
    r"^(\d{2}):(\d{2}):(\d{2})\.(\d{3})\s+\d+,(.+)$"
)
FILENAME_DATE_RE = re.compile(r"serial_(\d{4})(\d{2})(\d{2})_(\d{6})")


@dataclass
class SensorReading:
    timestamp: datetime
    temperature_c: Optional[float]        # SCD40
    humidity_pct: Optional[float]         # SCD40
    pressure_hpa: Optional[float]
    gas_kohm: Optional[float]
    iaq: Optional[float]
    iaq_accuracy: Optional[int]
    voc_ppm: Optional[float]
    bsec_eco2_ppm: Optional[float]        # never used for co2_ppm — no real CO2 sensor behind it
    scd40_co2_ppm: Optional[float]        # the real CO2 measurement
    light_lux: Optional[float]
    bme680_temperature_c: Optional[float]
    bme680_humidity_pct: Optional[float]
    source_file: str
    source_line_no: int


@dataclass
class MatchResult:
    reading: Optional[SensorReading]
    delta_minutes: Optional[float]
    within_window: bool
    candidates_considered: int
    files_considered: list[str]
    no_data_for_date: bool
    # The N readings nearest in time to the target, each paired with its
    # delta in minutes — sensor data in this workflow is never a live
    # synced capture, only ever "approximately around the same time" (per
    # the researcher: purchased/reference HSI images especially have no
    # real capture timestamp at all). Surfacing several nearby candidates
    # instead of just the single closest lets the operator sanity-check by
    # eye — e.g. pick around a CO2 spike from a chamber-opening event
    # rather than blindly trusting whichever line happens to be closest.
    nearby: list[tuple[SensorReading, float]] = None


def _parse_float(s: str) -> Optional[float]:
    try:
        return float(s)
    except (ValueError, TypeError):
        return None


def _parse_raw_line(line: str, file_date: date_type, source_file: str, line_no: int) -> Optional[SensorReading]:
    m = RAW_LINE_RE.match(line.strip())
    if not m:
        return None  # boot banners, "Connecting...", "Connection lost", etc. — not a data line
    hh, mm, ss, ms, rest = m.groups()
    values = [v.strip() for v in rest.split(",")]
    if len(values) != 14:
        return None  # truncated line (e.g. cut off mid-write) — skip rather than guess
    nums = [_parse_float(v) for v in values]
    try:
        ts = datetime.combine(file_date, time_type(int(hh), int(mm), int(ss), int(ms) * 1000))
    except ValueError:
        return None
    return SensorReading(
        timestamp=ts,
        temperature_c=nums[0],
        humidity_pct=nums[1],
        pressure_hpa=nums[2],
        gas_kohm=nums[3],
        iaq=nums[4],
        iaq_accuracy=int(nums[5]) if nums[5] is not None else None,
        voc_ppm=nums[6],
        bsec_eco2_ppm=nums[7],
        scd40_co2_ppm=nums[8],
        light_lux=nums[9],
        # nums[10], nums[11] = soil_raw, soil_moisture_pct — intentionally dropped
        bme680_temperature_c=nums[12],
        bme680_humidity_pct=nums[13],
        source_file=source_file,
        source_line_no=line_no,
    )


HEADERED_CSV_COLUMNS = [
    "Date", "Time", "Temperature_C", "Humidity_Percent", "Pressure_hPa", "Gas_kOhm",
    "IAQ", "IAQ_Accuracy", "VOC_ppm", "BSEC_eCO2_ppm", "SCD40_CO2_ppm", "Light_lux",
    "BME680_Temperature_C", "BME680_Humidity_Percent",
]


def _parse_headered_csv(path: Path) -> list[SensorReading]:
    import csv

    readings: list[SensorReading] = []
    with open(path, "r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or "Date" not in reader.fieldnames:
            return []
        for line_no, row in enumerate(reader, start=2):
            try:
                d = datetime.strptime(row["Date"], "%d-%m-%Y").date()
                t = datetime.strptime(row["Time"], "%H:%M:%S").time()
            except (ValueError, KeyError, TypeError):
                continue
            readings.append(
                SensorReading(
                    timestamp=datetime.combine(d, t),
                    temperature_c=_parse_float(row.get("Temperature_C", "")),
                    humidity_pct=_parse_float(row.get("Humidity_Percent", "")),
                    pressure_hpa=_parse_float(row.get("Pressure_hPa", "")),
                    gas_kohm=_parse_float(row.get("Gas_kOhm", "")),
                    iaq=_parse_float(row.get("IAQ", "")),
                    iaq_accuracy=int(v) if (v := _parse_float(row.get("IAQ_Accuracy", ""))) is not None else None,
                    voc_ppm=_parse_float(row.get("VOC_ppm", "")),
                    bsec_eco2_ppm=_parse_float(row.get("BSEC_eCO2_ppm", "")),
                    scd40_co2_ppm=_parse_float(row.get("SCD40_CO2_ppm", "")),
                    light_lux=_parse_float(row.get("Light_lux", "")),
                    bme680_temperature_c=_parse_float(row.get("BME680_Temperature_C", "")),
                    bme680_humidity_pct=_parse_float(row.get("BME680_Humidity_Percent", "")),
                    source_file=path.name,
                    source_line_no=line_no,
                )
            )
    return readings


def _file_date_from_name(path: Path) -> Optional[date_type]:
    m = FILENAME_DATE_RE.search(path.name)
    if not m:
        return None
    y, mo, d, _ = m.groups()
    try:
        return date_type(int(y), int(mo), int(d))
    except ValueError:
        return None


def _content_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def list_log_files_for_date(sensor_log_root: Path, target_date: date_type) -> list[Path]:
    """Every serial_*.txt / *.csv log file whose embedded date matches, with
    byte-identical duplicates (a reconnect that re-wrote the same content)
    collapsed to a single file so they're never double-counted."""
    if not sensor_log_root.exists():
        return []
    candidates: list[Path] = []
    for path in sorted(sensor_log_root.glob("serial_*.txt")):
        if _file_date_from_name(path) == target_date:
            candidates.append(path)
    for path in sorted(sensor_log_root.glob("*.csv")):
        candidates.append(path)  # headered CSVs are filtered by content date below

    seen_hashes: dict[str, Path] = {}
    deduped: list[Path] = []
    for path in candidates:
        try:
            if path.stat().st_size == 0:
                continue  # 0-byte file — nothing to read, not an error
            h = _content_hash(path)
        except OSError:
            continue
        if h in seen_hashes:
            continue  # identical content already counted under another filename
        seen_hashes[h] = path
        deduped.append(path)
    return deduped


def parse_log_file(path: Path, target_date: date_type) -> list[SensorReading]:
    if path.suffix.lower() == ".csv":
        return [r for r in _parse_headered_csv(path) if r.timestamp.date() == target_date]
    file_date = _file_date_from_name(path) or target_date
    readings: list[SensorReading] = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    for line_no, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        reading = _parse_raw_line(line, file_date, path.name, line_no)
        if reading is not None:
            readings.append(reading)
    return readings


def find_nearest_reading(
    sensor_log_root: Path,
    target_date: date_type,
    target_time: datetime,
    window_minutes: float,
    nearby_count: int = 5,
) -> MatchResult:
    files = list_log_files_for_date(sensor_log_root, target_date)
    if not files:
        return MatchResult(None, None, False, 0, [], no_data_for_date=True)

    all_readings: list[SensorReading] = []
    for f in files:
        all_readings.extend(parse_log_file(f, target_date))

    if not all_readings:
        return MatchResult(None, None, False, 0, [f.name for f in files], no_data_for_date=True)

    by_distance = sorted(all_readings, key=lambda r: abs((r.timestamp - target_time).total_seconds()))
    best = by_distance[0]
    delta_minutes = (best.timestamp - target_time).total_seconds() / 60.0
    nearby = [
        (r, round((r.timestamp - target_time).total_seconds() / 60.0, 2))
        for r in by_distance[:nearby_count]
    ]
    return MatchResult(
        reading=best,
        delta_minutes=round(delta_minutes, 2),
        within_window=abs(delta_minutes) <= window_minutes,
        candidates_considered=len(all_readings),
        files_considered=[f.name for f in files],
        no_data_for_date=False,
        nearby=nearby,
    )


def apply_sourcing_rules(reading: SensorReading) -> dict:
    """Field-sourcing rules from the study brief — never a naive column copy.

    - temperature_c/humidity_pct: SCD40's own values, not BME680's (BME680
      self-heats near the ESP32's WiFi radio). If SCD40 didn't report a
      value on this line, fall back to BME680's and say so explicitly.
    - co2_ppm: SCD40_CO2 only, never BSEC eCO2 (BME680 has no real CO2
      sensor — its eCO2 is a VOC-derived estimate).
    - voc_ppb: sensor reports ppm, stored as ppb (x1000) per the target
      schema's unit.
    - iaq: passed through, but flagged (not blocked) as a placeholder when
      IAQ_Accuracy is 0/missing — BSEC needs a burn-in period.
    """
    if reading.temperature_c is not None and reading.humidity_pct is not None:
        temperature_c = reading.temperature_c
        humidity_pct = reading.humidity_pct
        source = "scd40"
    else:
        temperature_c = reading.bme680_temperature_c
        humidity_pct = reading.bme680_humidity_pct
        source = "bme680"

    voc_ppb = reading.voc_ppm * 1000 if reading.voc_ppm is not None else None
    iaq_placeholder = reading.iaq_accuracy in (0, None)

    return {
        "temperature_c": temperature_c,
        "humidity_pct": humidity_pct,
        "sensor_source_temp_humidity": source,
        "co2_ppm": reading.scd40_co2_ppm,
        "voc_ppb": voc_ppb,
        "iaq_index": reading.iaq,
        "iaq_accuracy": reading.iaq_accuracy,
        "iaq_placeholder": iaq_placeholder,
        "pressure_hpa": reading.pressure_hpa,
        "light_lux": reading.light_lux,
    }
