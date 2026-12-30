# Chat Handout — Label option lists in the Fruit Observation Logger

*Written 2026-12-19 so that nothing from this chat is lost if the chat is deleted. This is separate from `PROJECT_HANDOUT.md` (the whole-project overview, last updated 2026-09-25), which was not changed.*

---

## 1. What was asked in this chat

1. Thanmayi pointed at this folder (`D:\MY PROJECTS\Fruit observation logger`) and asked for these four things, answered from the app itself:
   1. The **freshness grade** options (A, B, C, D) and what each one meant when she picked it.
   2. The **spoilage** options (fresh, mild decline, spoiled, severely spoiled) and what each meant.
   3. The **ripeness stage** options. She could already see the recorded ones (banana "5-yellow_green_tips", "6-all_yellow", "7-yellow_flecked_brown"; guava "2-light_green_mature" up to "5-deep_yellow_soft_overripe") and asked whether there were more options she never used, such as banana stages 1–4 or guava stage 1.
   4. The **defect** options, if they were a fixed list.
2. She then said: **leave out apple, answer for guava and banana only.** (Apple is kept in Appendix A below only so this file is complete.)
3. She finally asked for this handout, to be kept in the project folder, containing every detail.

## 2. Answers (guava and banana)

### 2.1 Freshness grade — same list for both fruits
Options in the form: blank ("not recorded"), A, B, C, D. The form shows this legend under the buttons (this is the only written meaning in the app):

| Grade | Meaning (legend text) |
|---|---|
| A | no visible defects, uniform colour, firm as expected |
| B | minor blemishes / small bruising (<10% surface) |
| C | noticeable defects (larger bruises, discolouration, early shrivelling), not yet spoiled |
| D | significant defects (heavy bruising, mould onset, splits) |

Stored as a plain text field (`freshness_grade`), not a strict enum in the backend. The dataset code ranks them A=0, B=1, C=2, D=3.

### 2.2 Spoilage level — same list for both fruits
Options: blank, `fresh`, `mild_decline`, `spoiled`, `severely_spoiled`. It is the **only strict enum** in the backend (`SpoilageLevel` in `backend/app/models/schemas.py`) because it is the primary ML classification target. The form marks it required (`spoilage_level *`). The dataset code ranks them fresh=0, mild_decline=1, spoiled=2, severely_spoiled=3.

**No written definition of what separates the four levels exists anywhere** — not in the app, README, PROJECT_HANDOUT, ARCHITECTURE, the data-collection workflow doc, or git history (one commit only). The meanings would have to come from Thanmayi. If a methodology section needs them, she should write them down.

### 2.3 Ripeness stage — one scale per fruit
Every option offered in the app (value stored → label shown). Each scale also has a "— (not recorded)" button.

**Banana — 7 stages** (standard commercial banana colour index, von Loesecke)

| # | Stored value | Label shown |
|---|---|---|
| 1 | `1-green_hard` | 1 — Green (hard, unripe) |
| 2 | `2-green_trace_yellow` | 2 — Green, trace of yellow |
| 3 | `3-more_green_than_yellow` | 3 — More green than yellow |
| 4 | `4-more_yellow_than_green` | 4 — More yellow than green |
| 5 | `5-yellow_green_tips` | 5 — Yellow with green tips |
| 6 | `6-all_yellow` | 6 — All yellow |
| 7 | `7-yellow_flecked_brown` | 7 — Yellow flecked with brown (fully ripe/senescent) |

**Guava — 5 stages** (skin-colour transition, standard in guava postharvest studies)

| # | Stored value | Label shown |
|---|---|---|
| 1 | `1-dark_green_unripe` | 1 — Dark green (unripe/hard) |
| 2 | `2-light_green_mature` | 2 — Light green (mature-green) |
| 3 | `3-green_yellow_turning` | 3 — Green-yellow (turning) |
| 4 | `4-yellow_ripe` | 4 — Yellow (ripe) |
| 5 | `5-deep_yellow_soft_overripe` | 5 — Deep yellow, softening (overripe) |

So the answer to her question is: **yes**, banana stages 1–4 and guava stage 1 were all offered in the app. Whether she ever *used* them cannot be told from this folder (see section 4).

Notes:
- Ripeness is stored as free text (`ripeness_stage`); the dropdown just constrains what the form lets her pick.
- The comment in the code says the scales are "non-destructive", picked once and applied identically to every observation, so the column is usable as a training feature and can be cited in a methodology section.
- Only banana, apple and guava have scales. Tomato, mango and orange (mentioned in `CLAUDE.md` as planned varieties) have **no** scale defined, so their stage list is empty.

### 2.4 Defect type — NOT a fixed list
`defect_type` is a **free-text input box** on both the capture screen and the review/editor screen. There is no dropdown, enum or preset list anywhere. Whatever defects were recorded are whatever she typed. (Related free-text fields: `texture_notes`, `incident_notes`, `general_notes`.)

## 3. Where this lives in the code (so it can be re-checked)

Project folder: `D:\MY PROJECTS\Fruit observation logger`

| What | File |
|---|---|
| Spoilage options, ripeness scales, freshness options + legend (all in one place, shared by capture and review screens) | `frontend/src/lib/observationConstants.js` |
| Spoilage strict enum (`SpoilageLevel`), field list, field types | `backend/app/models/schemas.py` |
| Capture screen form (freshness buttons ~line 493, ripeness ~499, spoilage ~504, defect text box ~516) | `frontend/src/screens/EntryScreen.jsx` |
| Review/editor screen (same fields, ~lines 192–215) | `frontend/src/screens/ReviewEntry.jsx` |
| Button components (`ButtonGroup`, `StageButtons`) | `frontend/src/components/FormControls.jsx` |
| Field grouping ("Quality label": freshness_grade, ripeness_stage, spoilage_level; "Notes": texture_notes, incident_notes, defect_type, general_notes) | `backend/app/api/schema_routes.py` |
| Rank maps used when building the dataset | `backend/app/api/dataset_routes.py` |

Background on the app (`CLAUDE.md`, `PROJECT_HANDOUT.md`): the app is the data-collection tool for the fruit digital-twin / shelf-life study (twelve fixed specimens: apple A01–A04, guava G01–G04, banana B01–B04; day 1 = 2026-08-28; banana disposed 2026-09-03, guava 2026-09-11 per the project handout). Each session pairs RGB / thermal / hyperspectral images with sensor readings and one shared metadata form.

## 4. What could NOT be answered, and how to finish it

- **Which options were actually used** (e.g. whether banana stages 1–4 or guava stage 1 ever appear in the data, and which defect strings she typed) is not in this folder. The saved observations are in daily Excel files. The app's `data/app_state/config.json` points to:
  - `D:/AMRITA/DESSERTATION PROJECT 1/ORIGINAL DATASET/EXCEL FILES/physical readings` (daily files)
  - `D:/AMRITA/DESSERTATION PROJECT 1/ORIGINAL DATASET/EXCEL FILES/fruit_metadata_reference.xlsx`
  - the master CSV export is under `data/exports/master_csv` in the project (not inspected in this chat).
  Those folders were **not connected** to this chat. If access is given, a follow-up can list the distinct values of `freshness_grade`, `ripeness_stage`, `spoilage_level` and `defect_type` per fruit and flag unused stages.
- **Her personal meaning of each spoilage level** and **how she actually chose each freshness grade** is not written down anywhere; only the legend above exists.

## 5. How this chat worked (for context)

- Access was requested and granted for the project folder only.
- The folder is large (about 6,860 files, mostly the backend `.venv`, `frontend/node_modules`, images); the answers came from targeted searches of the source files, not a full read.
- Nothing in the project was modified by this chat, apart from adding this handout file.

---

## Appendix A — Apple (excluded from the answers at Thanmayi's request)

Ripeness, 5 stages; per the code comments, stages 1, 3 and 5 were specified and **2 and 4 were interpolated** as transitional steps (the code says "flag if not what you meant"):

| # | Stored value | Label shown |
|---|---|---|
| 1 | `1-unripe_hard_pale` | 1 — Unripe (hard, predominantly green/pale) |
| 2 | `2-turning_still_hard` | 2 — Turning (colour developing, still hard) [interpolated] |
| 3 | `3-ripe_full_color_firm` | 3 — Ripe (full characteristic colour, firm-but-yields) |
| 4 | `4-past_peak_softening` | 4 — Past peak, softening [interpolated] |
| 5 | `5-overripe_soft_wrinkled` | 5 — Overripe/senescent (soft, wrinkling, possible mealiness) |

Freshness, spoilage and defect handling are identical to banana and guava (sections 2.1, 2.2, 2.4).
