"""File browser over the real (messy, organically-grown) photo folders.

Folder naming on disk is not a clean, consistent per-date convention —
inspecting the real tree turned up "DAY 1 RGB", "DAY 4 THERMAL IMAGES", and
a one-off "2026-08-31 (from thermal camera DC)" (a date the RGB camera
failed and the thermal camera's visual channel was used instead). So this
resolver does best-effort auto-guessing (by storage_day number AND literal
ISO date, since both conventions are used in practice) but always also
exposes a plain manual folder browse, per the brief: "a simple file list or
tree is enough" — auto-guess is a convenience, not a requirement to get right.

Media handling:
  - .jpg/.jpeg/.png       served directly.
  - .heic/.heif           converted to JPEG on the fly for preview (browsers
                           can't render HEIC), cached by (path, mtime).
  - .mp4/.mov             served as video — the Live Photo / video companion
                           of a shot, so the operator can scrub for the best
                           frame themselves rather than the app guessing one.
  - .bil / .hdr (HSI)     never rendered — filename/size/existence only, and
                           NOT extracted into a video/image any other way.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date as date_type
from pathlib import Path
from typing import Optional

IMAGE_EXTS = {".jpg", ".jpeg", ".png"}
HEIC_EXTS = {".heic", ".heif"}
VIDEO_EXTS = {".mp4", ".mov"}
HSI_EXTS = {".bil", ".hdr"}
RENDERABLE_EXTS = IMAGE_EXTS | HEIC_EXTS | VIDEO_EXTS

_DAY_PATTERNS_CACHE: dict[int, re.Pattern] = {}


def _day_pattern(storage_day: int) -> re.Pattern:
    if storage_day not in _DAY_PATTERNS_CACHE:
        _DAY_PATTERNS_CACHE[storage_day] = re.compile(
            rf"\bday[\s_-]*0*{storage_day}\b", re.IGNORECASE
        )
    return _DAY_PATTERNS_CACHE[storage_day]


@dataclass
class FileEntry:
    name: str
    relative_path: str  # relative to the configured root, for the preview endpoint
    size_bytes: int
    kind: str  # "image" | "heic" | "video" | "hsi_cube" | "other"


@dataclass
class FolderGuess:
    relative_path: str
    matched_by: str  # "storage_day" | "iso_date" | "both"
    entries: list[FileEntry] = field(default_factory=list)


def _classify(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in IMAGE_EXTS:
        return "image"
    if ext in HEIC_EXTS:
        return "heic"
    if ext in VIDEO_EXTS:
        return "video"
    if ext in HSI_EXTS:
        return "hsi_cube"
    return "other"


_TRAILING_NUMBER_RE = re.compile(r"(\d+)")


def _capture_order_key(path: Path) -> tuple:
    """Sort by the embedded frame/shot number, not the filename string —
    a plain alphabetical sort lumps every DC_* before every IR_* (since
    'D' < 'I'), which destroys the true chronological pairing/interleaving
    (IR_13184, DC_13185, IR_13186, DC_13187, ...) that the capture-order
    fruit-counting convention depends on. Falls back to the filename for
    anything with no embedded number."""
    numbers = _TRAILING_NUMBER_RE.findall(path.stem)
    if numbers:
        return (0, int(numbers[-1]), path.name.lower())
    return (1, 0, path.name.lower())


def _list_files_recursive(dir_path: Path, root: Path, max_files: int = 400) -> list[FileEntry]:
    entries: list[FileEntry] = []
    for p in sorted(dir_path.rglob("*"), key=_capture_order_key):
        if p.is_dir():
            continue
        if p.suffix.lower() == ".zip":
            continue  # not-yet-extracted archives — not browsable content
        try:
            size = p.stat().st_size
        except OSError:
            continue
        entries.append(FileEntry(
            name=p.name,
            relative_path=str(p.relative_to(root)).replace("\\", "/"),
            size_bytes=size,
            kind=_classify(p),
        ))
        if len(entries) >= max_files:
            break
    return entries


_MONTH_VARIANTS = {
    1: ["jan", "january"], 2: ["feb", "february"], 3: ["mar", "march"], 4: ["apr", "april"],
    5: ["may"], 6: ["jun", "june"], 7: ["jul", "july"], 8: ["aug", "august"],
    9: ["sep", "sept", "september"], 10: ["oct", "october"], 11: ["nov", "november"], 12: ["dec", "december"],
}
_CALENDAR_TEXT_CACHE: dict[date_type, re.Pattern] = {}


def _calendar_text_pattern(target_date: date_type) -> re.Pattern:
    """Matches a literal day-of-month + month name in a folder's own words —
    e.g. '29 Aug', '1 Sept', '2 sept' — independent of ISO format and of
    anyone's storage-day counting convention. Needed in practice: the real
    RGB folders are named this way, and their storage-day labeling turned
    out to run a day behind the Excel/sensor-log convention (Excel calls
    2026-08-28 day 1; the photo folders call 2026-08-29 'day 1'), so
    matching by storage-day number alone silently picks the wrong folder
    for this modality — calendar text sidesteps that mismatch entirely."""
    if target_date not in _CALENDAR_TEXT_CACHE:
        months = "|".join(_MONTH_VARIANTS[target_date.month])
        _CALENDAR_TEXT_CACHE[target_date] = re.compile(
            rf"\b0*{target_date.day}[\s_-]*({months})\b", re.IGNORECASE
        )
    return _CALENDAR_TEXT_CACHE[target_date]


def guess_folders_for_session(
    root: Path, target_date: date_type, storage_day: Optional[int]
) -> list[FolderGuess]:
    """Best-effort: which immediate subfolder(s) of `root` look like they hold
    this session's files, by storage-day number, literal ISO date, or a
    calendar-text date (e.g. '29 Aug') in the folder name — all three
    conventions are actually in use across the real folders. Returns
    possibly more than one guess (never silently picks one) or an empty
    list if nothing matches — caller always also offers the manual tree
    browse."""
    if not root.exists():
        return []
    iso = target_date.isoformat()
    day_re = _day_pattern(storage_day) if storage_day else None
    cal_re = _calendar_text_pattern(target_date)

    guesses: list[FolderGuess] = []
    for sub in sorted(p for p in root.iterdir() if p.is_dir()):
        by_day = bool(day_re and day_re.search(sub.name))
        by_iso = iso in sub.name
        by_cal = bool(cal_re.search(sub.name))
        if not (by_day or by_iso or by_cal):
            continue
        matched = [label for label, hit in (("storage_day", by_day), ("iso_date", by_iso), ("calendar_text", by_cal)) if hit]
        guesses.append(FolderGuess(
            relative_path=str(sub.relative_to(root)).replace("\\", "/"),
            matched_by="+".join(matched),
            entries=_list_files_recursive(sub, root),
        ))

    # storage-day counters have turned out to run inconsistently between
    # modalities (RGB folder labels drift out of sync with the Excel/sensor
    # convention — see calendar_text docstring above), so a guess backed
    # only by that number is the least trustworthy; put calendar/ISO-date
    # matches first rather than leaving guess order to sort a false lead.
    guesses.sort(key=lambda g: 0 if ("calendar_text" in g.matched_by or "iso_date" in g.matched_by) else 1)
    return guesses


def list_root_tree(root: Path) -> list[dict]:
    """Flat one-level listing of every top-level subfolder in `root`, each
    with its own file count — the manual fallback browse."""
    if not root.exists():
        return []
    out = []
    for sub in sorted(p for p in root.iterdir() if p.is_dir()):
        file_count = sum(1 for f in sub.rglob("*") if f.is_file() and f.suffix.lower() != ".zip")
        out.append({"relative_path": str(sub.relative_to(root)).replace("\\", "/"), "file_count": file_count})
    return out


def browse_subfolder(root: Path, relative_path: str) -> list[FileEntry]:
    target = (root / relative_path).resolve()
    root_resolved = root.resolve()
    if root_resolved not in target.parents and target != root_resolved:
        raise ValueError("path escapes configured root")
    if not target.exists() or not target.is_dir():
        return []
    return _list_files_recursive(target, root_resolved)


# ---------------------------------------------------------------------------
# HSI filename convention: "<SPECIES>_<index>_<VIEW>.bil" (+ .hdr sidecar) —
# unlike RGB/thermal, this one DOES let us auto-map to a fruit's species
# index, since the real files on disk already follow it exactly.
# ---------------------------------------------------------------------------

HSI_NAME_RE = re.compile(r"^([A-Za-z]+)_(\d+)_([A-Za-z]+)\.bil$", re.IGNORECASE)


def match_hsi_species_index(filename: str) -> Optional[tuple[str, int, str]]:
    m = HSI_NAME_RE.match(filename)
    if not m:
        return None
    species, idx, view = m.groups()
    return species.lower(), int(idx), view.upper()
