# Fruit Shelf-Life Study — Manual Data Entry Tool

The primary manual data-entry tool for the real 12-fruit shelf-life study
(A01–A04 apple, G01–G04 guava, B01–B04 banana). This is **not** a live
capture instrument — photos and sensor logs are captured independently, and
this tool is where you sit down afterward, look at the actual photo while
typing observations, and get environmental sensor values auto-filled from
the real logged sensor data instead of typing them by hand. Everything is
written straight into the existing per-day Excel workflow at
`EXCEL FILES/physical readings/<date>.xlsx` — never a new/separate format.

For the earlier, larger-scale live-capture design this replaced (batches,
ESP32 request-response, MongoDB Atlas, Google Drive), see
[ARCHITECTURE.md](ARCHITECTURE.md) — kept only as historical record.

## Status

| Piece | Status |
|---|---|
| Backend (FastAPI) | Built and verified against a sandbox copy of the real data, then re-verified read-only against the real files |
| Frontend (React/Vite) | Built and verified — all 4 screens, full save round-trip tested via a real browser |
| Excel read/write | Verified: merges into existing rows by header name, extends the header non-destructively, never touches other rows/columns, handles the file being open in Excel |
| Sensor log parsing | Verified against the real `serial_*.txt` dumps, including the 0-byte file, the single-line-before-disconnect file, and duplicate-content files |
| HEIC / video preview | Verified — HEIC converts to JPEG on the fly, `.mp4`/`.mov` play as video, `.bil`/`.hdr` are never rendered |
| Config | Pre-filled with the real folder paths already found on this machine (`D:\AMRITA\DESSERTATION PROJECT 1\ORIGINAL DATASET\...`) — verify in Settings before your first real save |

**Nothing was written to your real spreadsheets during development** — all
functional testing ran against a sandboxed copy under a scratch directory;
only read-only checks (`GET` requests) were run against the real files.

## Running it

```bash
cd backend
python -m venv .venv          # first time only
.venv/Scripts/activate
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8420
```

```bash
cd frontend
npm install                   # first time only
npm run dev
```

Open `http://127.0.0.1:5173`. First time: check **Settings** — the six data
folders are pre-filled with what was found on this machine; confirm they're
still right (a probe badge next to each shows what's actually there) and set
**Study start date** (defaults to 2026-08-28, day 1 of the study) before
your first save, since `storage_day` is computed from it.

## How it works

1. **Dashboard** — pick a date, see all 12 fruits as tiles with their
   has_rgb/has_thermal/has_hsi status for that date (pulled straight from
   that date's real Excel row, if it exists).
2. Click a fruit → **Entry screen**:
   - **Files** (left) — auto-guesses which folder holds that date's photos
     (by storage-day number and by literal date, since both conventions
     exist on disk), sorted by the embedded frame/shot number (not
     filename text — a plain alphabetical sort would lump every `DC_*`
     before every `IR_*` and destroy the true chronological order), with
     capture-order hints (apple/guava: first "top" shot starts a new fruit;
     banana: pointing right = fruit #1) and a manual folder browser as a
     fallback for anything the guess misses. HEIC files render as a normal
     preview; the Live Photo `.mp4`/`.mov` companion plays so you can pick
     the best frame yourself; HSI `.bil` cubes are never rendered, just
     listed (sorted so this fruit's own files come first, since HSI
     filenames already encode species/index/view) — note the current HSI
     apple set is purchased/reference data from TCE college, not this
     study's own synchronized capture, so it has no real capture timestamp
     at all. On the **thermal** tab, the paired visual/DC companion frame
     (the thermal camera's own RGB-like channel, `IR_N` ↔ `DC_N+1`) is
     shown alongside the thermal/IR image for context, with a one-click
     "also use as this fruit's RGB" action (the precedent already exists:
     2026-08-31 uses DC_ frames as an explicit RGB substitute).
   - **Observation** (right) — every field from the real schema, with
     `spoilage_level` as a strict dropdown (fresh / mild_decline / spoiled /
     severely_spoiled), plus a **sensor auto-fill** panel: pick a capture
     time, hit match, and it shows the nearest several real sensor readings
     (not just the single closest — no capture in this workflow is ever
     exactly time-synced, so you compare and pick the plausible one
     yourself, especially for CO2 around chamber-opening spikes) — each
     using SCD40 for temperature/humidity (not BME680, which runs ~2°C hot
     near the ESP32's WiFi radio), SCD40 for CO2 (never BME680's eCO2
     estimate), VOC converted to ppb, and a visible warning if IAQ accuracy
     is still 0 (BSEC hasn't finished its burn-in). Rows more than the
     configured window away are flagged red rather than silently preferred.
3. **Save** writes only that fruit's row into that date's real `.xlsx` —
   every other row and column, including anything already hand-typed, is
   left untouched. An internal audit log (`data/app_state/manual_entry_audit.jsonl`,
   not part of the Excel schema) records exactly which photo file(s) and
   sensor log line were used, for later traceability.
4. **Export** — no separate export pipeline; this just lists which day
   files exist and lets you download a copy.

## Never fabricated

Per the study's core principle: a blank cell plus an honest "not available"
flag beats a plausible-looking wrong number. Sensor fields stay blank with
`has_iot = N` when no log data exists for that date; a sensor match more
than 15 minutes (configurable) from the target time requires explicit
confirmation rather than being silently applied; `storage_day` is blank
until a study start date is set, not guessed.

## Repository layout

```
backend/          FastAPI app — app/services holds the real logic
                   (excel_service, sensor_log_service, photo_browser_service)
frontend/          React/Vite app — Dashboard, EntryScreen, Export, Settings
esp32-firmware/    Vestigial — designed for the earlier live-capture
                   architecture's sensor rig (MH-Z19B), not this study's
                   (SCD40). Not wired into the current app. Left in place,
                   untouched, in case it's useful reference later.
src-tauri/         Vestigial for the same reason — desktop packaging isn't
                   needed since this tool has no live-capture step tying it
                   to being on the same machine as the ESP32.
data/              Local app state only (config.json, audit log) —
                   gitignored. The actual study data lives entirely outside
                   this repo, wherever Settings points.
ARCHITECTURE.md    Historical — the original (superseded) live-capture design.
data-collection-and-storage-workflow.md   Historical — same era as above.
```
