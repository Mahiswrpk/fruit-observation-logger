"""Reads and writes the real per-day workbooks at
EXCEL FILES/physical readings/<session_date>.xlsx — the existing workflow
this tool writes into, not a new/separate output format.

Non-negotiable rules, per the study brief:
  - Update the existing file for that date; never create a duplicate.
  - Never blanket-overwrite a file — only the one row (by fruit_id) this
    save touches is written, cell-by-cell, by header name (not by column
    position), so a column a researcher has hand-typed into and any column
    beyond our known schema is left completely untouched.
  - New (sensor auto-fill) columns are appended after the existing ones,
    never inserted/reordered, so existing columns never shift.
  - If the file is open in Excel, the OS file lock makes the write fail —
    caught and surfaced as a clear "close Excel and retry" error, never a
    crash and never a silent skip.
"""
from __future__ import annotations

import os
from datetime import date as date_type
from pathlib import Path
from typing import Optional

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.models.schemas import ALL_COLUMNS, FRUIT_DISPOSAL_DATES, REAL_SCHEMA_COLUMNS

HEADER_FONT = Font(bold=True)


class WorkbookLockedError(Exception):
    """The day file is open in Excel (or otherwise locked) and can't be saved right now."""


def workbook_path(excel_root: Path, session_date: date_type) -> Path:
    return excel_root / f"{session_date.isoformat()}.xlsx"


def _sheet_name(session_date: date_type) -> str:
    return session_date.isoformat()  # matches the real files exactly, e.g. "2026-08-28"


def _header_row(ws: Worksheet) -> list[str]:
    return [c.value for c in ws[1]] if ws.max_row >= 1 else []


def _set_cell(ws: Worksheet, row: int, col: int, value) -> None:
    """`ws.cell(row, column, value=None)` is a silent no-op in openpyxl —
    its `value` kwarg only assigns when not None, treating a bare `value=
    None` as "just fetch the cell," not "clear it." Verified directly: a
    field an operator clears (e.g. correcting a wrong freshness_grade back
    to blank) would silently keep its old value in the real file forever
    while the app believed it had saved the clear. Always fetch-then-assign
    instead, so None is a real, explicit write."""
    cell = ws.cell(row=row, column=col)
    cell.value = value


def _ensure_header_columns(ws: Worksheet, columns: list[str]) -> list[str]:
    """Append any missing columns to the header, preserving the position of
    every column already there. Returns the resulting full header."""
    header = _header_row(ws)
    if not header or header == [None]:
        ws.append(columns)
        for cell in ws[1]:
            cell.font = HEADER_FONT
        return list(columns)
    for col in columns:
        if col not in header:
            new_idx = len(header) + 1
            ws.cell(row=1, column=new_idx, value=col).font = HEADER_FONT
            header.append(col)
    return header


def create_new_day_workbook(path: Path, session_date: date_type, fruits: list[dict]) -> None:
    """Seed a brand-new day file with all 12 fruit rows, mirroring the
    skeleton pattern already used in the real (pre-existing) day files:
    fruit_id/fruit_type/session_date/storage_day/harvest_date pre-filled,
    every observation field blank — EXCEPT this is a fallback path. The
    study's own `generate_daywise_templates.py` (external to this app,
    added 2026-09-14) is now the normal/authoritative source for a new
    day's skeleton — it also stamps `canonical_id` and disposal-aware
    defaults. This function only runs if this tool is used to save a day
    before that script has been run for it, so it mirrors those two things
    (never the `weight_g_filled`/`weight_g_imputed` backfill columns —
    those are computed after the fact, nothing to pre-fill) rather than
    silently producing an inconsistent, less-informed skeleton."""
    wb = Workbook()
    ws = wb.active
    ws.title = _sheet_name(session_date)
    # canonical_id sits right after fruit_id in every real file (matches
    # image filenames, e.g. APPLE1) — not part of ALL_COLUMNS/this app's own
    # schema (it's never read back or written to on an existing row), just
    # mirrored here so a file this tool creates isn't missing it.
    columns = [ALL_COLUMNS[0], "canonical_id", *ALL_COLUMNS[1:]]
    ws.append(columns)
    for cell in ws[1]:
        cell.font = HEADER_FONT
    ws.freeze_panes = "A2"
    for i, col in enumerate(columns, start=1):
        ws.column_dimensions[get_column_letter(i)].width = min(max(len(col), 10) + 2, 30)

    for f in fruits:
        row = {col: None for col in columns}
        row["fruit_id"] = f["fruit_id"]
        row["canonical_id"] = f"{f['fruit_type'].upper()}{f.get('species_index', '')}"
        row["fruit_type"] = f["fruit_type"]
        row["session_date"] = session_date.isoformat()
        row["storage_day"] = f.get("storage_day")
        row["harvest_date"] = f.get("harvest_date")

        disposal_date = FRUIT_DISPOSAL_DATES.get(f["fruit_type"])
        if disposal_date and session_date.isoformat() > disposal_date:
            row["has_rgb"] = row["has_thermal"] = row["has_hsi"] = row["has_iot"] = "N"
            row["general_notes"] = f"DISPOSED {disposal_date} -- fruit no longer monitored."

        ws.append([row.get(c) for c in columns])

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(path.name + ".tmp")
    wb.save(tmp_path)
    os.replace(tmp_path, path)


def read_row(excel_root: Path, session_date: date_type, fruit_id: str) -> Optional[dict]:
    path = workbook_path(excel_root, session_date)
    if not path.exists():
        return None
    wb = load_workbook(path, data_only=True)
    sheet_name = _sheet_name(session_date)
    ws = wb[sheet_name] if sheet_name in wb.sheetnames else wb.active
    header = _header_row(ws)
    if not header:
        return None
    for row in ws.iter_rows(min_row=2, values_only=True):
        record = dict(zip(header, row))
        if str(record.get("fruit_id") or "") == fruit_id:
            return record
    return None


def read_all_rows(excel_root: Path, session_date: date_type) -> dict[str, dict]:
    """Like read_row, but every fruit's row from one workbook open — used by
    the calendar summary, which otherwise would reopen the same day file
    once per fruit (12x for no reason)."""
    path = workbook_path(excel_root, session_date)
    if not path.exists():
        return {}
    wb = load_workbook(path, data_only=True)
    sheet_name = _sheet_name(session_date)
    ws = wb[sheet_name] if sheet_name in wb.sheetnames else wb.active
    header = _header_row(ws)
    if not header:
        return {}
    out: dict[str, dict] = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        record = dict(zip(header, row))
        fruit_id = str(record.get("fruit_id") or "")
        if fruit_id:
            out[fruit_id] = record
    return out


def upsert_row(
    excel_root: Path,
    session_date: date_type,
    fruit_id: str,
    fields: dict,
    fruits_template: list[dict],
) -> dict:
    """Write `fields` (a full ManualObservation.to_row_dict()) into this
    fruit's row for this date, creating the day file first if it doesn't
    exist yet. Returns the row as saved. Raises WorkbookLockedError if the
    file can't be written (e.g. open in Excel)."""
    path = workbook_path(excel_root, session_date)
    if not path.exists():
        create_new_day_workbook(path, session_date, fruits_template)

    try:
        wb = load_workbook(path)
    except PermissionError as exc:
        raise WorkbookLockedError(f"{path.name} could not be opened — is it open in Excel?") from exc

    sheet_name = _sheet_name(session_date)
    ws = wb[sheet_name] if sheet_name in wb.sheetnames else wb.active
    header = _ensure_header_columns(ws, ALL_COLUMNS)

    target_row_idx = None
    for row_idx in range(2, ws.max_row + 1):
        cell_val = ws.cell(row=row_idx, column=header.index("fruit_id") + 1).value
        if str(cell_val or "") == fruit_id:
            target_row_idx = row_idx
            break

    if target_row_idx is None:
        target_row_idx = ws.max_row + 1
        for col_idx, col_name in enumerate(header, start=1):
            _set_cell(ws, target_row_idx, col_idx, fields.get(col_name))
    else:
        for col_name, value in fields.items():
            col_idx = header.index(col_name) + 1
            _set_cell(ws, target_row_idx, col_idx, value)

    tmp_path = path.with_name(path.name + f".tmp{os.getpid()}")
    try:
        wb.save(tmp_path)
        os.replace(tmp_path, path)
    except PermissionError as exc:
        tmp_path.unlink(missing_ok=True)
        raise WorkbookLockedError(f"{path.name} could not be saved — close it in Excel and retry.") from exc

    return {header[i]: ws.cell(row=target_row_idx, column=i + 1).value for i in range(len(header))}


def modality_status(row: Optional[dict], modality: str) -> Optional[str]:
    """The hand-set has_rgb/has_thermal/has_hsi flag alone isn't trustworthy
    as a status indicator — a 2026-09-14 external audit of this dataset
    found dozens of rows flagged 'Y' with zero matching files on disk. Any
    status this app *displays* (tile badges, calendar counts, the browse
    table) trusts whether a file is actually linked instead — the
    `<modality>_files` column, which only this app's own assign flow ever
    populates — over a flag a person (or an old workflow) may have set by
    hand. Returns None only when the row doesn't exist at all yet, so that
    still reads as "not visited" rather than a false "N"."""
    if row is None:
        return None
    return "Y" if row.get(f"{modality}_files") else "N"


def list_existing_day_files(excel_root: Path) -> list[str]:
    if not excel_root.exists():
        return []
    dates = []
    for p in sorted(excel_root.glob("*.xlsx")):
        stem = p.stem
        if len(stem) == 10 and stem[4] == "-" and stem[7] == "-":
            dates.append(stem)
    return dates
