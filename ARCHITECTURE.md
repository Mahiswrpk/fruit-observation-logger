# Architecture Document — Fruit Digital Twin Data Acquisition Platform

> **⚠️ SUPERSEDED (2026-09-04).** This document designed a live-capture instrument
> (batches, ESP32 request-response, MongoDB Atlas, Google Drive) for a larger,
> not-yet-started study. The real study that's now underway is different in
> almost every particular — 12 fixed fruits (A01–A04 apple, G01–G04 guava,
> B01–B04 banana), photos and sensor logs captured independently and entered
> retrospectively, output straight into an existing per-day Excel workflow,
> no MongoDB/Drive/live-ESP32 at all. The app was rebuilt end-to-end for that
> reality. **See [README.md](README.md) for the current system.** This file is
> kept only as a historical record of the original design.

Status: **draft for review — no code written yet**. This document is the design contract for the instrument used to collect the MCA thesis training dataset. It must be approved before implementation begins.

---

## 0. Decisions Locked From Clarifying Questions

These were ambiguous in the original brief and are now settled — the rest of the document is built on them:

| Question | Decision |
|---|---|
| Fruit concurrency per chamber | One physical chamber holds **one variety at a time**, but **10–20 individual specimens** of that variety simultaneously (not one). Each specimen is its own `fruit_id` with a fixed slot. |
| Thermal/hyperspectral arrival timing | **Irregular, batched, possibly days later** (e.g. an offsite hyperspectral facility processes a week's chambers at once). Ingestion must search back across many past sessions, not just "today." |
| Connectivity during a session | **Local-first, assume often offline.** The app must work fully with zero internet; MongoDB/Drive sync happens later in the background. |
| Multi-user | **Single operator, no auth.** `operator`/`collector_id`/`annotator_id` are descriptive metadata fields typed into the form, not an identity/permission system. |
| Fruit identification in a crowded chamber | **Fixed position slots/tray.** Each specimen's `fruit_position` is a physical slot number that stays constant for its whole 10–15 day run — no sticker/QR needed. |
| ESP32 firmware | **Design from scratch** — this document defines the wire protocol, both host and firmware sides need to be built to it. |
| Local disk vs. Google Drive precedence | **Local hard disk is primary storage for everything, including images.** Google Drive is a **manually triggered, explicit upload** ("Upload" button), not an automatic background copy. MongoDB sync for JSON metadata *is* automatic/background, since that was already locked in the original spec and doesn't conflict with this. |

### Assumptions made to fill remaining gaps (flag for correction)

- **Frontend framework**: React (the researcher has prior Next.js/Express experience), served by FastAPI, running responsively both inside the Tauri desktop webview and over LAN in iPhone Safari. One frontend, not two.
- **Chamber count**: exactly one physical chamber exists (`chamber_id` is effectively a constant today, e.g. `CH-01`), reused sequentially across variety batches. The field stays in the schema so a second chamber is a non-breaking future addition.
- **Session-wide sensor cadence**: per the originally locked spec, each fruit's capture triggers its own live ESP32 request-response read — with 20 fruits that's ~20 near-simultaneous reads per session (a few minutes apart), which is intentional and fine since chamber conditions barely move in that window.
- **Google Drive auth**: OAuth2 installed-app flow against your personal Google account (not a service account), token cached locally. Reasonable for a single-operator tool; revisit if this becomes a shared/lab account.
- **Sacrificial samples**: a fruit can be marked `is_sacrificial_sample` and given a `status: removed` at any session; it then stops appearing in future session grids but its historical observations remain queryable.
- **CSV export source of truth**: the master CSV is always regenerated from MongoDB (the query layer), never hand-assembled from local files, so it can never silently drift from the DB.

If any of these assumptions are wrong, say so before implementation starts — several (frontend framework, chamber count) touch a lot of the design below.

---

## 1. System Overview & Core Concepts

```
                     ┌─────────────────────────────────────────┐
                     │              Laptop (Tauri)              │
                     │                                           │
   iPhone (Safari) ──┼──►  FastAPI backend  ◄──USB serial──► ESP32
   over LAN wifi      │        │      │                          │
                     │        │      └──► local disk (data/)     │
                     │        │              │  primary store    │
                     │        │              │                   │
                     │        ├──background──┤                   │
                     │        │  sync worker │                   │
                     │        ▼              ▼                   │
                     │   MongoDB Atlas   Google Drive             │
                     │   (auto, when     (manual "Upload"        │
                     │    online)         button only)            │
                     └─────────────────────────────────────────┘
```

**Entity hierarchy:**

- **Batch** (`experiment_batch`) — one variety's full run: e.g. "banana, 15 specimens, 2026-08-07 → 2026-08-21." Belongs to a `chamber_id`.
- **Fruit** (`fruit_id`) — one physical specimen within a batch, occupying one fixed `fruit_position` slot for its whole life in the chamber. Can be flagged `is_sacrificial_sample` and retired mid-batch.
- **Session** (`imaging_session`) — one day-part across the whole batch, e.g. `2026-08-07-AM`. Not its own stored document type; it's a grouping key. A session is "complete" when every active fruit in the batch has an observation for it.
- **Observation** — the atomic unit: one JSON file per fruit-per-session, matching the full master metadata schema. This is the file synced into MongoDB and the row that ends up in both the master CSV and the master Excel workbook.
- **Import event** — a thermal/hyperspectral file arriving out-of-band, matched (with operator confirmation) to an existing observation and merged into it.

---

## 2. Folder Structure (Local Disk — the Primary Store)

```
data/
  batches/
    <experiment_batch_id>/                  e.g. banana-2026-08
      batch_manifest.json                   variety, chamber_id, start/planned-end date, specimen count, status
      specimens/
        <fruit_id>/                         e.g. banana-2026-08-p07
          fruit_manifest.json                fruit_position, harvest_date, source, packaging_type,
                                              is_sacrificial_sample, sacrificed_at, status
          sessions/
            2026-08-07-AM.json                ← ONE JSON PER FRUIT-PER-SESSION (source of truth)
            2026-08-07-PM.json
            ...
          images/
            rgb/2026-08-07-AM.jpg
            thermal/2026-08-07-AM.tiff        (absent until an import matches it — may be days later)
            hyperspectral/2026-08-07-AM/      (cube formats are often multi-file: .hdr + .raw/.bin)

  sensor_logs/
    <chamber_id>/
      2026-08.jsonl                          append-only background log, one line per reading, every 30–60s

  imports/
    incoming/                                watched folder root — point offsite/SD-card drops here
      thermal/
      hyperspectral/
    processed/                                originals moved here after a confirmed match (audit trail)
    import_log.jsonl                          every match decision: auto-suggested + operator-confirmed/overridden

  exports/
    master_csv/
      fruit_observations_20260807_213000.csv
      latest.csv                              always the most recent successful export

  sync_queue/
    pending_mongo/                            observation refs awaiting DB sync (auto-retried)
    pending_drive/                            image refs awaiting upload (only enqueued by explicit "Upload" click)

  app_state/
    config.json                               chamber_id, ESP32 port, Mongo URI, Drive token ref, data dir
    crash_recovery/
      *.tmp                                    orphaned atomic-write temp files, reconciled on next startup
      corrupted/                                quarantined unparseable JSON, timestamped
```

Every write into `sessions/*.json`, `fruit_manifest.json`, and images uses a **write-to-`.tmp`-then-rename** pattern so a power loss mid-write can never leave a half-written file in place (detailed in §14).

---

## 3. MongoDB Schema

Database: `fruit_digital_twin`. All research fields below are exactly as specified in the locked master schema — none renamed or dropped. System fields are additive and clearly separated.

### `observations` (primary collection — mirrors the per-fruit-per-session JSON)

```
Research fields (verbatim from master schema):
  fruit_id, fruit_variety, experiment_batch, chamber_id, fruit_position, is_sacrificial_sample
  harvest_date, source, packaging_type
  acquisition_datetime, imaging_session, collector_id, operator, annotator_id
  camera_model, camera_distance, camera_angle
  rgb_filename, thermal_filename, hyperspectral_filename
  spectral_range, number_of_bands, white_reference, dark_reference
  temperature, humidity, CO2, VOC, IAQ, light_intensity, pressure
  weight, length, width, diameter, estimated_volume, estimated_density
  freshness_grade, ripeness_stage, spoilage_level, defect_type, shelf_life_remaining
  sensor_calibration_date, lighting_condition, storage_location, storage_method, session_notes

System fields:
  _id, schema_version, local_file_path
  rgb_checksum_sha256, thermal_checksum_sha256, hyperspectral_checksum_sha256
  sensor_read_status ("ok" | "partial" | "unavailable")   ← ESP32 read health at capture time
  completeness ("rgb_only" | "rgb+thermal" | "rgb+hs" | "complete")  ← derived, for digital-twin queries
  sync_status ("pending" | "synced" | "conflict"), synced_at
  created_at, updated_at
```

Indexes: unique compound `(fruit_id, imaging_session)`; secondary indexes on `experiment_batch`, `fruit_variety`, `acquisition_datetime`, `completeness`.

### `fruits`
`fruit_id, fruit_variety, experiment_batch, chamber_id, fruit_position, harvest_date, source, packaging_type, is_sacrificial_sample, sacrificed_at, status ("active"|"removed"|"completed"), created_at`

### `batches`
`experiment_batch, fruit_variety, chamber_id, start_date, planned_end_date, actual_end_date, specimen_count, status, notes`

### `sensor_log`
`chamber_id, timestamp, temperature, humidity, CO2, VOC, IAQ, light_intensity, pressure, source ("background"|"capture"), linked_observation_id (nullable)` — this is the continuous record the import matcher searches against.

### `import_events` (audit trail for thermal/hyperspectral matching)
`import_id, file_path, modality, checksum_sha256, detected_timestamp, candidate_matches: [{fruit_id, imaging_session, confidence, time_delta_seconds}], chosen_match, operator_confirmed (bool), confirmed_at`

### `sync_log`
`entity_type, entity_id, direction ("local_to_mongo"|"local_to_drive"), status, error, attempted_at` — operational debugging trail, not research data.

---

## 4. Screen-by-Screen UI Design

The frontend is one responsive React app served by FastAPI. It's used two ways: inside the Tauri desktop webview (control-panel-oriented: setup, import, sync, export, diagnostics) and over LAN in iPhone Safari (capture-oriented: session view + capture form). Same screens, responsive layout.

1. **Dashboard / Home** — active batch(es), today's session progress ("AM session: 14/18 fruits done"), ESP32/Mongo/Drive/disk status badges, quick-jump to today's session.

2. **Batch Setup** — create a new `experiment_batch`: pick variety, confirm `chamber_id`, specimen count, assign `fruit_position` slots (1..N grid matching the physical tray), shared defaults for `harvest_date`/`source`/`packaging_type`/`sensor_calibration_date`/`storage_location`/`storage_method` (overridable per fruit later), planned duration (10–15 days).

3. **Session View** (the core screen, session-first per the locked UI principle) — date/AM-PM picker (defaults to now), a grid of tiles — one per active fruit in the batch, showing slot number, thumbnail once captured, status (pending/captured/needs-review). Tapping a tile opens its capture form. This is the screen used repeatedly, ~20 times per session.

4. **Fruit Capture Form** — one shared form per fruit-per-session, not per image type:
   - Live sensor panel (read-only): fetched from ESP32 the moment the form opens — temperature, humidity, CO2, VOC, IAQ, light_intensity, pressure. Shows a spinner/error state if the ESP32 read fails, with a manual-entry fallback.
   - RGB capture: `<input type="file" capture="environment">` on mobile (native camera), file picker on desktop.
   - Thermal / hyperspectral preview slots: show "not yet available — awaiting import" if unmatched, else the matched preview with a small confidence/delta badge.
   - Physical measurement fields (weight, length, width, diameter — volume/density auto-computed).
   - Quality label fields (freshness_grade, ripeness_stage, spoilage_level, defect_type, shelf_life_remaining).
   - Experiment condition fields, pre-filled from batch defaults, editable.
   - `session_notes` free text.
   - "Mark sacrificial / remove from batch" toggle.
   - Save → atomic local write, queues Mongo sync; form drafts to browser storage so an ESP32/camera failure mid-entry doesn't lose typed data.

5. **Import & Match** (thermal/hyperspectral ingestion) — point at `imports/incoming/` (or pick files manually, since a facility export might arrive on a drive rather than through the watched folder live). Shows each new file's extracted timestamp, ranked candidate matches (nearest `sensor_log` timestamp + nearest session window, searched across **all** past sessions since arrival can be days late) with a confidence score and time delta. Operator confirms or manually reassigns fruit/session. On confirm: file is copied into the specimen's `images/` tree, the observation JSON + Mongo doc are updated, and the decision is logged to `import_events`.

6. **Upload / Sync Center** — local-only vs. Drive-uploaded image counts, local-only vs. Mongo-synced observation counts, a prominent manual **"Upload to Drive"** button (per the locked decision — nothing auto-uploads to Drive) with resumable per-file progress, a **"Sync to Mongo"** action (auto-retries in the background too), retry-failed, connectivity indicators.

7. **History / Browse** — filterable table/gallery of past observations (variety, batch, date range, grade), detail view showing every field plus all three image previews, with an edit-with-audit-trail capability.

8. **Export** — a live master Excel workbook (`fruit_observations.xlsx`) that rebuilds automatically after every observation save — one sheet per calendar day, one row per observation, full schema as columns — plus a manual "Regenerate" button for when the auto-update was skipped (e.g. the file was open in Excel at save time); and the master CSV, regenerated from MongoDB on demand, with `latest.csv` viewable/downloadable and an export log.

9. **Settings** — ESP32 serial port picker + "test read" button, `chamber_id`, Google account connect (OAuth), MongoDB connection string, data folder path, background logger interval.

10. **Diagnostics** — ESP32 last-seen timestamp, background logger status, disk space remaining, last successful Mongo sync / Drive upload, error log viewer.

---

## 5. Navigation Flow

```
Home
 ├─► Batch Setup ──► Session View
 │                        │
 │                        ├─► Fruit Capture Form  (repeats ~10-20×/session)
 │                        │        │
 │                        │        └─► back to Session View (progress updates)
 │                        │
 │                        └─► Session complete ──► (optional) Upload/Sync Center
 │
 ├─► Import & Match   (independent, triggered whenever files arrive — any day)
 ├─► Upload/Sync Center
 ├─► History/Browse ──► Observation Detail
 ├─► Export
 ├─► Settings
 └─► Diagnostics
```

Mobile (iPhone) is used almost exclusively for **Session View → Fruit Capture Form**. Everything else is realistically a desktop/Tauri activity (bigger screen, drag-and-drop from an external drive for imports, etc.).

---

## 6. End-to-End User Workflow (day in the life)

1. **Batch start** (once per variety): Batch Setup — create the batch, assign 10–20 fruits to tray slots.
2. **Twice daily, per session**: open Session View on the iPhone → tap fruit #1 → capture form opens, ESP32 read fires automatically, snap RGB photo, fill weight/grade/notes → save → tap fruit #2 → repeat until the grid is all green. No internet required for any of this.
3. **Whenever convenient** (same day or much later): open Upload/Sync Center on the laptop, hit "Upload to Drive" to push newly captured RGB images; Mongo sync happens automatically in the background whenever the laptop has internet.
4. **When thermal/hyperspectral files arrive** (days later, from an offsite facility or SD card): Import & Match screen — point at the folder, review the suggested matches against the session's history, confirm each, done. Every retroactively-matched file updates the existing observation rather than creating a new one.
5. **Automatically, no action needed**: the master Excel workbook (`fruit_observations.xlsx`) refreshes itself after every save. **Periodically**: Export → regenerate master CSV for analysis (a separate, on-demand, MongoDB-sourced projection).
6. **End of batch**: mark batch `status: completed`, start the next variety's Batch Setup.

---

## 7. Backend Module Architecture (Python/FastAPI)

```
backend/
  api/            routers: batches, fruits, sessions, observations, esp32, imports, sync, exports, config, health
  core/           config loader, atomic file I/O helper, ID generation, pydantic schema definitions
  serial/         esp32_client.py, background_logger.py
  ingestion/      watcher.py (watchdog), matcher.py, checksum.py
  storage/        local_repo.py, mongo_repo.py, drive_client.py, sync_queue.py
  export/         csv_exporter.py, xlsx_exporter.py
  models/         pydantic: FruitObservation, FruitManifest, BatchManifest, SensorReading, ImportEvent
  services/       orchestration: ObservationService, ImportService, SyncService, ExportService
```

The **pydantic models in `models/`** are the single source of truth for the master schema — the frontend's capture form is generated/validated against the same field list (via a `/api/schema` endpoint or a shared JSON schema export), so the "don't simplify or drop a field" requirement can't silently drift between backend and UI.

---

## 8. Class Organization (key backend classes)

- `ESP32Client` — owns the serial connection; `read()` does one request-response cycle with timeout+retry; used both by live capture and by the background logger (same code path, different callers — the ESP32 itself doesn't need to know who's asking).
- `BackgroundLogger` — asyncio task, calls `ESP32Client.read()` every 30–60s, appends to `sensor_logs/<chamber>/*.jsonl` and `sensor_log` in Mongo (queued like everything else).
- `LocalRepository` — all reads/writes under `data/`, owns the atomic-write helper and the folder-structure conventions from §2.
- `MongoRepository` — pymongo wrapper, upsert-by-`(fruit_id, imaging_session)` semantics.
- `DriveClient` — Google Drive API v3, resumable upload session management, only invoked by explicit user action via `SyncService`.
- `SyncQueueWorker` — background asyncio task draining `sync_queue/pending_mongo` with retry/backoff; a separate manually-triggered path drains `pending_drive` on demand.
- `ImportMatcher` — given a new file's timestamp, ranks candidate `(fruit_id, imaging_session)` matches against `sensor_log` and session windows across the batch's whole history; returns confidence + delta.
- `ObservationService` — the orchestration point capture-form saves go through: validate → local write → checksum → enqueue Mongo sync → update `completeness`.
- `CSVExporter` — Mongo aggregation → `exports/master_csv/*.csv`.

---

## 9. Internal API Design (FastAPI)

```
GET    /api/health

GET    /api/batches                       POST /api/batches
GET    /api/batches/{batch_id}
GET    /api/batches/{batch_id}/fruits      PATCH /api/fruits/{fruit_id}     (e.g. mark sacrificial)

GET    /api/sessions?batch_id=&date=       (grid data: which fruits done/pending for a session)

GET    /api/esp32/status
GET    /api/esp32/read                     (live request-response, used at capture time)

POST   /api/observations                   (multipart: JSON fields + RGB file; create-or-update)
GET    /api/observations/{fruit_id}/{imaging_session}
GET    /api/observations?filters...

POST   /api/imports/scan                   (manual trigger; watchdog also runs this automatically)
GET    /api/imports/pending
POST   /api/imports/{import_id}/confirm    {fruit_id, imaging_session}

POST   /api/sync/mongo                     (manual trigger; also automatic in background)
POST   /api/sync/drive                     (manual only — this is the "Upload" button)
GET    /api/sync/status

POST   /api/export/csv
GET    /api/export/csv/latest

GET/PUT /api/config
```

---

## 10. ESP32 Communication Protocol Spec (designed from scratch)

**Transport**: USB-serial, 115200 baud, newline-delimited JSON, UTF-8. The firmware is a **dumb sensor server** — it only ever responds to a `read` command; it does not run its own autonomous logging loop. Both live-capture reads and the 30–60s background log come from the *host* calling the same command, which keeps the firmware trivially simple and gives one code path to test.

**Host → device**:
```json
{"cmd": "read", "req_id": "<uuid-or-null>"}
{"cmd": "ping"}
```

**Device → host** (response to `read`):
```json
{
  "status": "ok",
  "req_id": "<echoed or null>",
  "device_uptime_ms": 123456,
  "readings": {
    "temperature_c": 24.3, "humidity_pct": 61.2, "pressure_hpa": 1004.1,
    "voc_index": 142, "iaq": 55,
    "co2_ppm": 612,
    "light_lux": 340.5
  },
  "sensor_status": {"bme680": "ok", "bh1750": "ok", "mhz19b": "ok"}
}
```

- If an individual sensor read fails, its `readings` value is `null` and `sensor_status` for it is `"error"` (or `"warming_up"` for the MH-Z19B's known multi-minute post-power-on warm-up) — a partial reading is still returned rather than failing the whole response, and the host flags the observation `sensor_read_status: "partial"`.
- **Host-side timeout**: 2s, 2 retries, then `sensor_read_status: "unavailable"` and the capture form falls back to manual entry so a bad connection never blocks logging.
- **Reconnect**: on a pyserial exception, the host retries the port every 5s and surfaces a red status badge; the background logger simply records a gap rather than crashing.

---

## 11. Storage Pipeline

```
Capture form submit
  → pydantic validation (schema-complete, ranges sanity-checked but not hard-blocking)
  → LocalRepository: atomic write of session JSON (.tmp → rename)
  → atomic write of RGB image into images/rgb/
  → SHA-256 checksum computed and stored
  → completeness recomputed (rgb_only / rgb+thermal / rgb+hs / complete)
  → enqueue sync_queue/pending_mongo (immediate attempt if online, else queued)
```

Google Drive is deliberately **not** part of this automatic chain — images sit on local disk until the operator explicitly hits "Upload to Drive" in the Sync Center (§4.6), which is the locked decision from today's clarification.

Master CSV is always regenerated from MongoDB, never assembled from local files directly, so it can never silently diverge from the queryable layer — MongoDB is the DB of record, local JSON is the write-time source of truth, and CSV is a read-only projection of Mongo.

**Master Excel workbook** (`data/exports/master_excel/fruit_observations.xlsx`) is a second, separate projection with different goals: it's rebuilt from **local disk** (not Mongo), so it stays current even fully offline, and the rebuild is triggered automatically as the last step of `ObservationService.save()` — not on a schedule, not on demand — so it's never more than one save behind. It is always a full rebuild (every sheet, every row, regenerated from scratch each time) rather than an incremental patch, for the same reason the CSV export is: a partial/incremental writer risks silent drift from the source of truth, and at this dataset's scale (a handful of day-sheets, tens of rows each) a full rebuild costs milliseconds. Layout is one sheet per calendar day (`acquisition_datetime`'s date, e.g. `2026-08-20`) rather than one flat sheet, per the researcher's request — new days simply add new tabs as collection continues. If the file is open in Excel at save time, Windows' file lock makes the rebuild fail; this is caught and logged rather than failing the observation save, and the Export screen's manual "Regenerate" button catches the workbook up once the file is closed.

---

## 12. Backup Pipeline

- **Images**: local disk (primary, always) → manual "Upload to Drive" → Drive (secondary, off-device copy). No automatic image backup, per today's decision — bandwidth/control is the operator's call.
- **JSON metadata**: local disk (source of truth) → automatic background sync (whenever online) → MongoDB Atlas (secondary, queryable copy). This was already locked in the original spec and isn't touched by today's clarification.
- **Not built now, easy to add later**: a periodic full-folder snapshot of `data/` to an external drive or NAS path. The folder structure in §2 is self-contained, so this would be a simple scheduled copy job if you decide you want a third redundancy layer — noted under Future Extensibility rather than built now, since you didn't ask for it.

---

## 13. Validation Pipeline

- **Schema validation**: pydantic model enforces the full master field list. Fields that are legitimately empty until a later import (`thermal_filename`, `hyperspectral_filename`, and the hyperspectral setup fields) are nullable with a `completeness` flag rather than hard-required — an RGB-only observation is a valid, saveable state.
- **Range sanity checks**: implausible sensor values (e.g. negative humidity) are flagged (`needs_review`) rather than blocking the save — a bad reading shouldn't cost you the whole observation.
- **Duplicate protection**: `(fruit_id, imaging_session)` is unique; re-saving the same fruit/session prompts an explicit "overwrite existing observation?" confirmation rather than silently doubling records.
- **Import checksum verification**: every ingested thermal/hyperspectral file gets a SHA-256 recorded at import time, so corruption/duplication is detectable later.
- **Filename/path consistency**: images are always written under generated, predictable paths (not user-supplied names) so the `*_filename` fields in the schema always resolve.

---

## 14. Error Recovery Strategy

| Failure | Recovery |
|---|---|
| **Camera/photo capture fails** | Form stays open, entered fields (including the already-fetched sensor reading) are preserved in browser draft storage; operator retries the capture without re-entering data. |
| **ESP32 disconnects** | Auto-reconnect every 5s; capture falls back to manual sensor entry with `sensor_read_status: "unavailable"`; background logger records a gap instead of crashing. |
| **Power loss mid-write** | All writes (JSON + images) use write-to-`.tmp`-then-rename, so a partial file is never visible under its real name; on next startup a recovery scan reconciles/cleans any orphaned `.tmp` files in `app_state/crash_recovery/`. |
| **Crash mid-Drive-upload** | Drive's resumable upload sessions are persisted in `sync_queue/pending_drive`, so a restart resumes rather than re-uploads from zero. |
| **Disk full** | Pre-write free-space check (threshold e.g. 2 GB); new captures are blocked with a clear error rather than risking a silent partial write; Diagnostics surfaces remaining space proactively. |
| **Corrupted metadata JSON** | Unparseable files are quarantined to `app_state/crash_recovery/corrupted/` with a timestamp rather than being overwritten; if a synced Mongo copy exists it's offered as a recovery source. |
| **MongoDB unreachable** | Local JSON write already succeeded before any sync attempt, so no data is lost; `sync_queue/pending_mongo` retries with backoff and the UI shows a pending-sync count. |

---

## 15. Security Considerations

Single-operator, no-auth by design (per §0), but still worth locking down since the FastAPI server is reachable over LAN for the phone:

- Bind FastAPI to the **LAN interface only**, never `0.0.0.0` exposed beyond the trusted home/lab wifi — this is a private-network tool, not a public service.
- Store the Google Drive OAuth token and MongoDB connection string outside plaintext JSON where feasible (OS keychain / Tauri secure storage), not committed to the repo.
- Validate uploaded image files by actual content/mimetype, not just extension, and always write them under generated filenames — never trust a client-supplied filename for a disk path (path traversal hygiene).
- No PII is collected (fruit data only), so the sensitivity here is really "don't leak your Drive/Mongo credentials," not data-subject privacy.

---

## 16. Future Extensibility

- **Digital twin / AI inference**: `schema_version` and the `completeness` flag let a separate read-only training pipeline query "complete triads" (RGB+thermal+HS) directly from Mongo without touching the capture path. Predictions can later attach as an additive `inference` sub-document (`predicted_shelf_life`, `model_version`, …) without altering the research schema.
- **Multi-user**: `operator`/`collector_id`/`annotator_id` already exist as schema fields; a lightweight profile switcher (no real auth) is a small addition if a second person starts logging sessions; full auth would slot into FastAPI as a dependency without restructuring the routes in §9.
- **Multiple chambers**: `chamber_id` is already first-class throughout; a second physical chamber just means a second `ESP32Client` on a different serial port mapped to a new `chamber_id` — no schema change.
- **Remote/multi-device sync**: because local JSON (write-time truth) and MongoDB (query layer) are already split, a second laptop pointed at the same Atlas cluster is close to drop-in; the main new work would be avoiding two devices touching the same `(fruit_id, imaging_session)` at once, which is unlikely given one-chamber-per-batch usage.
- **Third backup layer**: a scheduled full-folder mirror of `data/` to an external drive/NAS, deferred per §12.

---

## Open Items for Your Review

1. Confirm the frontend framework assumption (React) — or say what you'd prefer.
2. Confirm one physical chamber today (the `chamber_id` design supports more later regardless).
3. Confirm Drive OAuth against your personal Google account is acceptable, vs. wanting a dedicated service account.
4. Anything in the ESP32 protocol (§10) you want different before firmware work starts on it.

Once you've reviewed and corrected anything above, I'll move to implementation.
