"""storage_day = calendar days since the study began, 1-indexed, the same
number for every fruit regardless of species on a given date (verified
against the real day-files: 2026-08-28 -> 1, 2026-08-31 -> 4 for every
fruit). Never fabricated — blank when study_start_date hasn't been set in
Settings, since it's pure date arithmetic off a value the operator must
confirm once, not a guess."""
from __future__ import annotations

from datetime import date as date_type
from typing import Optional


def compute_storage_day(study_start_date: Optional[str], session_date: date_type) -> Optional[int]:
    if not study_start_date:
        return None
    start = date_type.fromisoformat(study_start_date)
    return (session_date - start).days + 1
