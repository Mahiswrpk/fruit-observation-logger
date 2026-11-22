"""Loads the 12-fruit roster from fruit_metadata_reference.xlsx (the real
reference file already in use) — falls back to the hardcoded fruit_id/type
list only when that file isn't configured/reachable yet, so /api/fruits
never 500s before Settings is filled in, but always prefers the real source
once it is (harvest_date in particular should come from here, never typed
by hand — it's the same value every session for a given fruit)."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from app.models.schemas import FALLBACK_FRUITS

_ID_INDEX_RE = re.compile(r"(\d+)$")


def _species_index(fruit_id: str) -> int:
    m = _ID_INDEX_RE.search(fruit_id)
    return int(m.group(1)) if m else 0


def load_fruit_registry(fruit_metadata_path: Optional[Path]) -> list[dict]:
    if not fruit_metadata_path or not Path(fruit_metadata_path).exists():
        return [dict(f, variety=None, cultivation_location=None, harvest_date=None, notes=None) for f in FALLBACK_FRUITS]

    import openpyxl

    wb = openpyxl.load_workbook(fruit_metadata_path, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    header = [str(h).strip() if h else "" for h in rows[0]]
    out = []
    for row in rows[1:]:
        record = dict(zip(header, row))
        fruit_id = record.get("fruit_id")
        if not fruit_id:
            continue
        harvest_date = record.get("harvest_date")
        out.append({
            "fruit_id": str(fruit_id),
            "fruit_type": str(record.get("fruit_type") or "").strip().lower(),
            "species_index": _species_index(str(fruit_id)),
            "variety": record.get("variety"),
            "cultivation_location": record.get("cultivation_location"),
            "harvest_date": harvest_date.isoformat() if hasattr(harvest_date, "isoformat") else harvest_date,
            "notes": record.get("notes"),
        })
    return sorted(out, key=lambda f: (f["fruit_type"], f["species_index"]))
