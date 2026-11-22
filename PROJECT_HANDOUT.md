# Fruit Shelf-Life Study — Project Handout

*A one-stop overview of the research, the real study underway, and the tool built to support it. Last updated 2026-09-25.*

---

## 1. The research this feeds into

This tool is one working component of a larger MCA thesis project: a Digital Twin–driven, explainable multimodal AI framework for real-time fruit quality assessment and dynamic shelf-life prediction (Amrita Vishwa Vidyapeetham). The thesis argues that manual fruit grading doesn't scale and can't track change over time, and proposes tracking individual fruits continuously — combining RGB, thermal, and hyperspectral imaging with environmental sensor data — rather than grading a fruit once at a single moment. The full research framing, novelty claims, and modeling plan live in the original project handbook; this document is scoped narrowly to the *data collection* side: what's actually being collected right now, and the software built to record it.

## 2. The study actually underway

Twelve fixed specimens, three varieties, four fruits each:

| Variety | Fruit IDs |
|---|---|
| Apple | A01, A02, A03, A04 |
| Guava | G01, G02, G03, G04 |
| Banana | B01, B02, B03, B04 |

Each fruit is tracked from a fixed study start date (day 1 = 2026-08-28) until it's disposed of. Banana and guava have already reached that point — banana was disposed 2026-09-03, guava 2026-09-11 — so those two varieties' data collection windows are closed; apple is still ongoing as of this writing, with no disposal date yet (and none guessed ahead of time — see the "never fabricated" principle in §6).

This is a considerably smaller, more tightly scoped run than the thesis's original ambition (a multi-batch, 6,000+ sample collection across five varieties). It's the real, currently-executing study; the five-variety plan remains documented in the original handbook as the broader target this feeds into.

### What's captured per fruit, per session

Twice a day where practical, a fruit gets:

- an **RGB photo** (phone camera),
- a **thermal image** (dedicated thermal camera, with a paired visual/"DC" companion frame from the same camera for context),
- occasionally a **hyperspectral (HSI) cube** — note the current apple HSI set is purchased/reference data from TCE college, not this study's own synchronized capture, so it carries no real capture timestamp,
- an **environmental sensor reading**, logged independently by an ESP32 sitting in the storage chamber,
- **physical measurements and quality labels**, entered by the researcher (weight, dimensions, freshness grade, ripeness stage, spoilage level, defect type, notes).

### Sensor hardware, as it actually evolved

The chamber's ESP32 originally ran BME680 (temperature/humidity/VOC/IAQ/pressure) plus a CO2 sensor. In practice, BME680's temperature reading runs consistently hot (~2°C) because it sits close to the ESP32's WiFi radio, and its CO2 is only an estimate (eCO2 via BSEC), not a true reading. An SCD40 sensor was added to the rig and is now the preferred source for temperature, humidity, and true CO2 — BME680 is kept only as an explicit, clearly-flagged fallback, never silently substituted. The serial log format reflects this: each line carries 14 values including both BME680's and SCD40's readings side by side, so the record shows what each sensor actually said rather than picking a winner in the firmware.

## 3. How data collection actually works today

The original plan (documented in `ARCHITECTURE.md`, now superseded) was a **live-capture instrument**: open an app, select a fruit, trigger the camera and an ESP32 sensor read together, save immediately. That's not how the real study ended up running. In practice, photos and sensor logs are captured independently in the field — the phone/thermal camera fill up their own folders, the ESP32 writes its own raw serial log files — and the researcher sits down **afterward** to review what was captured and type in the corresponding observation. Reasons this shape stuck: capture happens under real field conditions where a tightly-synced live workflow wasn't practical, and the researcher already had an existing per-day Excel structure in use before this tool existed, which the tool now feeds into rather than replaces.

So the tool's job narrowed to: make that after-the-fact entry step fast and accurate — show the right photo next to the right sensor reading, auto-fill what can be trusted, and write it into the real spreadsheet without disturbing anything already there.

## 4. The tool

A local web app — FastAPI backend, React/Vite frontend, run from the researcher's own laptop (`http://127.0.0.1:5173`). No cloud database, no Google Drive integration, no live ESP32 connection while the app is running — all of that was part of the original plan and was removed when the study's real shape became clear. The ESP32 firmware and a scaffolded Tauri desktop shell still exist in the repository (`esp32-firmware/`, `src-tauri/`) but are vestigial: left in place as reference, not wired into the current app.

### Screens

1. **Dashboard** — pick a date, see all 12 fruits as tiles showing that date's `has_rgb`/`has_thermal`/`has_hsi` status, read straight from the real Excel row for that date if one exists.
2. **Entry screen** (per fruit) — the core workflow:
   - *Files panel*: auto-guesses which folder holds that date's photos (matching by both storage-day number and literal date, since the real folder tree uses both conventions inconsistently), sorted by embedded shot number rather than filename text, with a manual folder browser as a fallback. HEIC photos preview as JPEG on the fly; the Live Photo video companion plays so the researcher can pick the best frame themselves; HSI `.bil` files are listed but never rendered (there's nothing sensible to render). Species-specific capture-order hints help disambiguate which shots belong to which fruit (e.g. for apple/guava, the first "top" shot starts a new fruit; for banana, camera orientation marks fruit #1).
   - *Observation panel*: every field from the real Excel schema, `spoilage_level` as a strict dropdown (fresh / mild_decline / spoiled / severely_spoiled) since it's the primary ML classification target, everything else free text. A sensor auto-fill panel lets the researcher pick a capture time and see the nearest several real sensor readings — not just the single closest, since no capture in this workflow is exactly time-synced — with anything outside a configurable window (default 15 minutes) flagged red rather than silently offered as if it were reliable.
3. **Export** — not a generator; there's no separate export pipeline to run. This screen just lists which day files already exist on disk and offers a copy to download. Every save already wrote directly into the real file, immediately.
4. **Settings** — six independently configurable folder paths (RGB root, thermal root, HSI root, sensor log root, Excel root, fruit metadata file) plus the study start date used to compute each fruit's storage day. Nothing is hardcoded or guessed; the app refuses to assume a folder layout and shows a clear "not configured" state with a live probe badge until each path is set and confirmed to exist.

### Where the data actually lives

Every fruit's observation is written straight into the researcher's **existing** per-day workbook at `EXCEL FILES/physical readings/<session_date>.xlsx` — this tool does not invent a new storage format or a separate database. Non-negotiable rules the write path follows:

- Update the existing file for that date; never create a duplicate.
- Touch only the one row (matched by `fruit_id`), written cell-by-cell **by header name**, not column position — anything a researcher has already hand-typed into that file, and any column outside the known schema, is left completely untouched.
- New columns (the sensor auto-fill fields, and the photo filename columns below) are appended after the existing ones, never inserted or reordered, so existing columns never shift under the researcher's feet.
- If the file is open in Excel, the OS file lock makes the write fail — this is caught and surfaced as a clear "close Excel and retry" message, never a crash and never a silent skip.

### The real schema (verbatim, nothing renamed or dropped)

```
fruit_id, fruit_type, session_date, session_time, storage_day, harvest_date,
has_rgb, has_thermal, has_hsi, has_iot,
weight_g, length_mm, width_mm, diameter_mm,
freshness_grade, ripeness_stage, spoilage_level,
texture_notes, incident_notes, defect_type, general_notes
```

Appended sensor auto-fill columns: `temperature_c, humidity_pct, co2_ppm, voc_ppb, iaq_index, iaq_accuracy, pressure_hpa, light_lux, sensor_source_temp_humidity, sensor_matched_file, sensor_matched_timestamp, sensor_time_offset_minutes`.

Appended photo-tracking columns (added 2026-09-07, once `has_rgb`/`has_thermal`/`has_hsi` alone proved not to answer "which file, exactly, backed this row"): `rgb_files, thermal_files, hsi_files` — the real, already-renamed filenames copied into each modality's `_renamed/` folder for that row, comma-separated in shot order, so the exact source image behind any row is always recoverable straight from the spreadsheet rather than only from a side log.

A parallel, append-only audit log (`data/app_state/manual_entry_audit.jsonl`, not part of the Excel schema itself) records exactly which photo file(s) and which sensor log line were used for each save, for later traceability.

## 5. Sensor log parsing

Two formats are handled, matching what's actually on disk:

- **Raw serial dumps** (`serial_YYYYMMDD_HHMMSS.txt`) — one line per reading, timestamp plus 14 comma-separated values covering both BME680 and SCD40 channels (temperature, humidity, pressure, gas resistance, IAQ + accuracy, VOC, BSEC eCO2 [never used], SCD40 CO2 [the real value], light, plus two soil-sensor fields that aren't used in this project). Duplicate files (e.g. from a reconnect-retry) are deduped by SHA-256 before parsing so nothing double-counts, and known failure cases — 0-byte files, a single line before a disconnect — are handled without crashing.
- **A headered CSV format** — not seen on disk yet during this build, but parsed the same way if it ever appears.

## 6. Never fabricated

The tool's core data-integrity principle, applied everywhere: **a blank cell plus an honest "not available" flag beats a plausible-looking wrong number.**

- Sensor fields stay blank with `has_iot = N` when no log data exists for that date, rather than interpolating a guess.
- A sensor match more than the configured window (15 minutes by default) from the target capture time requires explicit researcher confirmation rather than being silently applied.
- `storage_day` stays blank until a study start date is actually set, never estimated.
- Apple's disposal date is absent from the record because it genuinely isn't known yet — not filled with a placeholder or an assumption.

## 7. Status

| Piece | Status |
|---|---|
| Backend (FastAPI) | Built and verified against a sandbox copy of the real data, then re-verified read-only against the real files |
| Frontend (React/Vite) | Built and verified — all 4 screens, full save round-trip tested via a real browser |
| Excel read/write | Verified: merges into existing rows by header name, extends the header non-destructively, never touches other rows/columns, handles the file being open in Excel |
| Sensor log parsing | Verified against the real `serial_*.txt` dumps, including edge cases (0-byte, single-line, duplicate-content files) |
| HEIC / video / HSI preview | Verified — HEIC converts to JPEG on the fly, `.mp4`/`.mov` play as video, `.bil`/`.hdr` are listed but never rendered |
| Config | Pre-filled with the real folder paths already found on the researcher's machine; verified in Settings before first real save |

Nothing was written to the real spreadsheets during development — all functional testing ran against a sandboxed copy; only read-only checks were run against the real files.

## 8. What changed from the original plan, and why

The project's first design (`ARCHITECTURE.md`) specified a live-capture instrument: batch/session management, an ESP32 request-response sensor read triggered at the moment of each photo, MongoDB Atlas as the queryable metadata store, and Google Drive for image backup — built for a larger, not-yet-started study across five varieties. That document was marked superseded on 2026-09-04, once the real study was underway and turned out to differ in almost every particular: 12 fixed fruits instead of a large multi-batch run, photos and sensor logs captured independently rather than live through the app, and output required to land in an Excel workflow the researcher was already using rather than a new database. The app was rebuilt end-to-end to match that reality rather than forcing the real study into the original design. `ARCHITECTURE.md` and `data-collection-and-storage-workflow.md` remain in the repository as a historical record of that first design and the reasoning behind it, but this handout and `README.md` describe the system as it actually works today.

## 9. Repository map

```
backend/          FastAPI app — app/services holds the real logic:
                   excel_service.py     read/write the real per-day workbooks
                   sensor_log_service.py  parse & match ESP32 serial logs
                   photo_browser_service.py  resolve/preview real photo folders
                   audit_log_service.py  append-only traceability log
                   fruit_registry_service.py  the 12-fruit reference list
                   storage_day.py       storage-day number from study start date
frontend/         React/Vite app — Dashboard, EntryScreen, Export, Settings
esp32-firmware/   Vestigial — designed for the original live-capture sensor
                  rig (MH-Z19B-era), not wired into the current app
src-tauri/        Vestigial — desktop packaging isn't needed since this tool
                  has no live-capture step tying it to one machine
data/             Local app state only (config.json, audit log) — gitignored;
                  the real study data lives entirely outside this repo,
                  wherever Settings points
ARCHITECTURE.md   Historical — the original, superseded live-capture design
README.md         Current, operational — how to actually run the tool
data-collection-and-storage-workflow.md   Historical — same era as ARCHITECTURE.md
PROJECT_HANDOUT.md  This file
```
