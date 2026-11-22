> **⚠️ SUPERSEDED (2026-09-04).** Written for the original live-capture,
> multi-tier-backup design (MongoDB Atlas, Google Drive, external HDD). The
> real study now running uses a simpler manual-entry tool instead — see
> [README.md](README.md). Kept as historical record only.

# Data Collection & Storage Workflow — Fruit Digital Twin Project

This document describes, in full detail, how data moves through the system: from the moment a fruit is lifted out of the chamber to the moment its image and sensor data are safely stored in three redundant locations (laptop, external hard drive, and cloud). It's written to be pasted into the main project file and used as the source material for a Claude Code build prompt.

---

## 1. Data Collection Philosophy

Every acquisition event is treated as one **observation**: one fruit, at one session (morning or evening), producing up to three images (RGB, thermal, hyperspectral), one set of environmental sensor readings, one set of physical measurements, and one set of quality labels — all bound together as a single record. Nothing is collected or stored per-image-type separately; the fruit and the moment in time are the organizing unit, not the camera.

Two properties make this dataset scientifically usable later:

- **Permanent fruit identity.** Each fruit gets a fixed ID (e.g. `A01`) and a fixed position in the chamber for its entire 10-15 day life, so every day's observation is unambiguously the same physical fruit.
- **Environmental synchronization.** Every image must be paired with the exact environmental conditions (temperature, humidity, CO2, VOC, IAQ, light, pressure) present at the moment it was captured — not an average, not an estimate, but the actual reading from that moment.

---

## 2. Complete Step-by-Step Collection Workflow

**Pre-session setup**
1. Operator opens the app and selects (or the app auto-suggests) today's active session — e.g. "Apple, Batch 1, Day 4, Morning."
2. App shows the list of fruits due for this session with a done/pending progress indicator.

**Step 1 — Record environmental baseline**
3. Before the chamber is opened, the app requests a sensor reading from the ESP32 over USB serial. This baseline reading represents the undisturbed chamber environment and is logged separately from per-fruit readings.

**Step 2 — Open the chamber**
4. Chamber is opened only after the baseline is captured, and only for as long as needed, to avoid disturbing the environment mid-measurement.

**Step 3 — Per-fruit loop (repeated for every fruit due this session)**
5. Operator selects the fruit (e.g. `A01`) in the app, opening its detail panel.
6. **RGB capture**: operator opens the app on their iPhone (Safari, over the same wifi network as the laptop), taps the camera-capture input, photographs the fruit from its predefined viewpoints, and the photo uploads immediately to the laptop's local server.
7. **Thermal capture**: thermal camera photographs the same viewpoints; images land in a watched folder on the laptop (via cable, SD card copy, or direct transfer — mechanism is camera-agnostic, see Section 4).
8. **Hyperspectral capture** (once per day, not every session): white reference shot, dark reference shot, then the fruit scan itself, following the fixed-distance/fixed-orientation protocol. This file also lands in a watched folder, and may arrive same-day or later via external media (Section 4.2).
9. **Sensor reading**: the app requests the ESP32's latest reading at the moment of capture and attaches it directly to this fruit's observation record — not the chamber baseline from Step 1, a fresh per-fruit reading.
10. **Physical measurements**: weight (digital scale), length/width/diameter (digital Vernier caliper) entered into the app; estimated volume and density are auto-computed from these plus multi-view RGB silhouettes.
11. **Quality labels**: freshness grade, ripeness stage, spoilage level, defect type, and shelf-life estimate are assigned by the annotator directly in the app.
12. **Save & validate**: the app checks that all required fields are present, all three image files (where applicable) are linked, no duplicate fruit ID exists for this session, and the sensor reading is within a plausible range. Only then can the fruit be marked "done" for this session.
13. Fruit is returned to its exact original position in the chamber.
14. Repeat from step 5 for the next fruit.

**Closing out**
15. Once every fruit is marked done, the chamber is closed and the session is marked complete.
16. The app runs its end-of-session backup pass (Section 6) automatically in the background — this does not block starting the next session.

---

## 3. Sensor Synchronization Mechanism

Two synchronization modes run simultaneously:

**Primary — request/response, live.** At the exact moment of each fruit's capture, the laptop asks the ESP32 for its latest reading and writes that value straight into the observation. This is the value of record whenever it's available. Delay is negligible (well under a second).

**Redundant — continuous background log.** Independent of any capture event, the ESP32 (or the laptop polling it) logs a full sensor snapshot every 30-60 seconds to a standalone time-series log for the whole session, running the entire time the chamber is active. This log exists purely as a safety net.

**Why the redundant log matters:** it's what lets us retroactively attach correct sensor data to images that weren't captured through the live app flow at all — specifically hyperspectral (and sometimes thermal) images that arrive later via hard drive from an offsite camera or facility. See Section 4.2.

---

## 4. Multimodal File Transfer

### 4.1 RGB (phone)
A plain web camera-capture input in Safari opens the iPhone's camera directly — no app install. The photo uploads over the local wifi network to the laptop's server the instant it's taken, tagged immediately with the currently-selected fruit and session.

### 4.2 Thermal & hyperspectral (camera-agnostic watched-folder ingestion)
We don't yet know the exact connection method for the thermal or hyperspectral camera (direct cable, SD card, or an offsite facility's own export process), so the ingestion pipeline is built to not care:

1. A designated "incoming" folder (or an explicitly chosen external drive/folder) is watched by the app, or manually pointed to by the operator on import.
2. For each new file found, the app reads its timestamp — EXIF metadata if present, otherwise filesystem created/modified time, otherwise the camera's own internal capture log if it keeps one.
3. **If captured live during a normal session** (camera cabled to the laptop, operator working through the app in real time): the file is matched to the fruit currently selected in the app, and the live request-response sensor reading already taken for that fruit is used.
4. **If captured out-of-band** (e.g. hyperspectral scans done at an offsite facility, files handed over later on a hard drive): the app matches each file's timestamp against the continuous background sensor log (Section 3) to find the closest reading within a tolerance window (default ±2 minutes, configurable). It also tries to match the file to the correct fruit ID and session based on filename patterns, capture order, and any session notes the operator logged at the time (e.g. "scanned A01-A08 in position order, 2:15-2:40pm").
5. Every automatic match — sensor reading and fruit assignment — is shown to the operator in an import review screen with its confidence/time-delta, for confirmation or manual correction before it's committed to the dataset. Nothing is silently auto-assigned without a review step for out-of-band imports.
6. A SHA-256 checksum is computed for every imported file at this point, before it's copied anywhere else, so corruption during transfer (SD card, hard drive, cable) can always be detected later.

**Clock discipline:** if the offsite camera keeps its own internal timestamp, sync its clock to the laptop's clock (or note the offset) before each offsite session — this is what makes timestamp-based matching trustworthy rather than approximate.

### 4.3 Large hyperspectral files
The full hyperspectral cube is never loaded into the UI. On import, a lightweight preview (single-band grayscale or false-color RGB composite) is generated once and cached; the UI always shows this preview instantly, while the full cube is only opened on-demand by tools that actually need it (e.g. the Colab training pipeline).

---

## 5. Storage Architecture — Multi-Tier Design

Five tiers, each with a distinct job. A given file is never "in" only one tier for long — the point of this design is that every file ends up durably in at least two places, and the metadata layer always knows which physical/cloud locations currently hold a copy of each file.

| Tier | What it holds | Role |
|---|---|---|
| **0. Session cache** | In-progress captures not yet validated | Temporary; cleared once an observation is saved and validated |
| **1. Local laptop disk** | JSON per observation (source of truth) + recent images | Working tier — what the app reads/writes during active collection, works fully offline |
| **2. External hard drive** | Archived images, especially large hyperspectral cubes | Bulk/durable secondary copy, see Section 6 |
| **3. Google Drive** | Cloud copy of all images, mirroring local folder structure | Offsite backup + what Colab mounts directly for training |
| **4. MongoDB Atlas** | All metadata (not raw images) | Queryable index — powers search/filter/session views in the app, and tracks *where* each file's copies currently live |
| **5. Master CSV** | Flat export of all observations | Auto-generated from MongoDB for quick analysis in pandas; never hand-edited |

The JSON-per-observation file (Tier 1) is the authoritative record: one file per fruit-per-session, referencing all three image filenames plus the full metadata schema. MongoDB is synced from these JSON files whenever online, and is what the app's UI actually queries. Nothing is stored solely in MongoDB — if MongoDB were ever lost, every observation could be rebuilt from the JSON files.

---

## 6. Handling the External Hard Drive Specifically

**Why it's needed:** hyperspectral cubes can be very large (hundreds of spectral bands per pixel), and a laptop's internal drive will fill up well before a multi-month, multi-variety collection run is finished. The external HDD is the durable bulk archive that the laptop doesn't have to permanently hold everything on.

**How the app treats it:**

- The drive is registered, not just assumed. On first use, the app writes a small hidden marker file at the drive's root containing a unique volume ID. From then on, the app recognizes "this is HDD-001" regardless of which drive letter Windows assigns it on a given day (drive letters change between plug-ins, the volume ID doesn't).
- Every stored file's location is tracked in its observation JSON and in MongoDB as a list of confirmed locations — e.g. `["laptop_local", "HDD-001", "google_drive"]` — not a single path. A file isn't considered "safe" until it exists in at least two of these.
- **End-of-session (or nightly) migration job:** verified, checksummed images are copied from the laptop to the external HDD (if connected) and queued for Drive upload. Only after a file is confirmed present and checksum-matched on at least one additional tier is it eligible to be pruned from local disk to free space — and even then, pruning is manual/opt-in, never automatic, since you may want the working copy available for quick review.
- **If the HDD isn't plugged in** when a migration job runs, that job simply queues and retries next time it's connected — it never blocks collection, which continues writing to local disk regardless.
- **Retrieval when the HDD is disconnected:** the lightweight preview (Section 4.3) and full metadata are always available locally and on Drive regardless of the HDD's connection status, so browsing the Dataset Explorer never stalls. If someone tries to open the full-resolution hyperspectral cube for a file that only lives on the HDD right now, the app shows "Full file offline — reconnect HDD-001 to access" (or "cloud copy available" if Drive also has it, offering that instead).

---

## 7. Backup & Redundancy Pipeline

- **Automatic nightly sync**: new local files are pushed toward both the external HDD (if connected) and Google Drive.
- **Duplicate prevention**: filename + checksum are compared before re-uploading; unchanged files already present on a target are skipped.
- **Resumable uploads**: large hyperspectral files upload in chunks; an interrupted upload resumes rather than restarting, and never blocks the rest of the app while it runs in the background.
- **Offline-first**: the app works fully offline during active collection. Anything that can't reach the HDD or Drive right now is queued, not lost, and syncs automatically the next time that target becomes available (drive plugged in, wifi restored).
- **Target: at least 3 copies of every file, across at least 2 different physical media, with at least 1 offsite** — laptop + external HDD covers the two local media, Google Drive covers offsite.

---

## 8. Data Integrity & Validation

- SHA-256 checksum generated at capture/import time and stored in the observation JSON.
- Checksum re-verified at every copy hop (local → HDD, local → Drive) — a mismatch flags the copy as corrupted rather than silently accepting it.
- A periodic (e.g. weekly) consistency audit confirms: every observation JSON's referenced image files are present somewhere in the tracked locations, no orphaned files exist, checksums still match, and all required metadata fields are non-null. Gaps are surfaced immediately rather than discovered at training time.

---

## 9. Retrieval — Low-Latency Access

Browsing the dataset (Dataset Explorer) never has to touch a large raw file: previews/thumbnails for every modality are generated once at capture/import time and always kept on the fast, always-available tiers (local + Drive), never solely on the external HDD. Full-resolution files — especially hyperspectral cubes — are only pulled on demand, by whatever process actually needs the raw data (e.g. the Colab training pipeline mounting Drive directly, or an operator explicitly requesting a full-res download).

---

## 10. Summary — What Lives Where

| Data | Primary location | Secondary/backup |
|---|---|---|
| Observation JSON (metadata) | Local laptop disk | MongoDB Atlas, Google Drive |
| RGB images | Local laptop disk | Google Drive, external HDD |
| Thermal images | Local laptop disk | Google Drive, external HDD |
| Hyperspectral cubes | External HDD (bulk archive) | Google Drive |
| Image previews/thumbnails | Local laptop disk | Google Drive |
| Continuous sensor log | Local laptop disk | Google Drive (batched) |
| Queryable metadata index | MongoDB Atlas | Rebuildable from JSON files |
| Flat analysis export | Master CSV (auto-generated) | Regenerated on demand, not authoritative |
