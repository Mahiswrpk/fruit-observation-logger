"""Assigns a browsed file to a fruit's specific view (TOP/BOTTOM/SIDE1-4) by
COPYING it into a new, cleanly-named file — never renaming/moving the
source in place, since the thermal DC_/IR_ pairing and the Live Photo
JPG/MP4 pairing both locate their companion by the *original* filename;
mutating that in place would break them for that file. The copy is fully
idempotent: re-assigning the same fruit/day/modality/view again just
overwrites the same deterministic filename, since the name never depends
on which source file produced it.

Naming convention (exact, per the researcher): <FRUITTYPE><SPECIES_INDEX>_
<MODALITY>_DAY<STORAGE_DAY>_<VIEW>, e.g. APPLE1_RGB_DAY1_TOP.jpg — written
into `_renamed/` alongside whichever modality root it's assigned into.
"""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.core.config import get_config
from app.core.roots import optional_root

router = APIRouter(prefix="/api/browse", tags=["browse"])

Modality = Literal["rgb", "thermal", "hsi"]
# Four distinct side shots per fruit, numbered only to keep them apart — not
# a claimed fixed rotational reference (see EntryScreen.jsx SIDE_VIEWS).
View = Literal["TOP", "BOTTOM", "SIDE1", "SIDE2", "SIDE3", "SIDE4"]
VIEWS_BY_MODALITY: dict[str, list[str]] = {
    "rgb": ["TOP", "BOTTOM", "SIDE1", "SIDE2", "SIDE3", "SIDE4"],
    "thermal": ["TOP", "BOTTOM", "SIDE1", "SIDE2", "SIDE3", "SIDE4"],
    "hsi": ["TOP", "BOTTOM"],
}


def _modality_root(config, modality: Modality) -> Path | None:
    value = {
        "rgb": config.rgb_photo_root,
        "thermal": config.thermal_photo_root,
        "hsi": config.hsi_photo_root,
    }[modality]
    return optional_root(value)


def _stem(fruit_type: str, species_index: int, modality: str, storage_day: int, view: str) -> str:
    """The exact, shared naming convention `assign_file` writes and
    `list_assigned` looks for — kept in one place so the two can never drift
    apart from each other."""
    return f"{fruit_type.upper()}{species_index}_{modality.upper()}_DAY{storage_day}_{view}"


class AssignRequest(BaseModel):
    source_modality: Modality
    source_path: str
    target_modality: Modality
    fruit_type: str
    species_index: int
    storage_day: int | None
    view: View


@router.post("/assign")
async def assign_file(body: AssignRequest) -> dict:
    if body.storage_day is None:
        raise HTTPException(400, "storage_day is unknown for this date — set study_start_date on the Settings screen first.")

    config = get_config()
    source_root = _modality_root(config, body.source_modality)
    if source_root is None:
        raise HTTPException(400, f"{body.source_modality} photo root is not configured yet.")
    target_root = _modality_root(config, body.target_modality)
    if target_root is None:
        raise HTTPException(400, f"{body.target_modality} photo root is not configured yet.")

    source = (source_root / body.source_path).resolve()
    if source_root.resolve() not in source.parents:
        raise HTTPException(403, "source path escapes its configured root")
    if not source.is_file():
        raise HTTPException(404, "source file not found")

    dest_dir = target_root / "_renamed"
    dest_dir.mkdir(parents=True, exist_ok=True)
    stem = _stem(body.fruit_type, body.species_index, body.target_modality, body.storage_day, body.view)
    dest = dest_dir / f"{stem}{source.suffix.lower()}"

    tmp_dest = dest.with_name(dest.name + ".tmp")
    shutil.copy2(source, tmp_dest)
    tmp_dest.replace(dest)

    # HSI cubes need their .hdr sidecar to be usable — copy it alongside
    # under the same new stem if present.
    hdr_source = source.with_name(source.name + ".hdr")
    if hdr_source.exists():
        hdr_dest = dest.with_name(dest.name + ".hdr")
        tmp_hdr = hdr_dest.with_name(hdr_dest.name + ".tmp")
        shutil.copy2(hdr_source, tmp_hdr)
        tmp_hdr.replace(hdr_dest)

    relative_path = str(dest.relative_to(target_root)).replace("\\", "/")
    return {"relative_path": relative_path, "filename": dest.name, "source_path": body.source_path}


class UnassignRequest(BaseModel):
    target_modality: Modality
    relative_path: str  # the _renamed/... path returned by /assign


@router.post("/unassign")
async def unassign_file(body: UnassignRequest) -> dict:
    """Removes a previously-assigned (renamed/copied) file. Restricted to
    paths under `_renamed/` — this can only ever delete a derived copy this
    app itself created, never a raw source file, so it's always safe/
    reversible (re-assigning recreates it)."""
    if "_renamed" not in Path(body.relative_path).parts:
        raise HTTPException(400, "only files under _renamed/ can be removed this way")

    config = get_config()
    target_root = _modality_root(config, body.target_modality)
    if target_root is None:
        raise HTTPException(400, f"{body.target_modality} photo root is not configured yet.")

    target_root_resolved = target_root.resolve()
    target = (target_root / body.relative_path).resolve()
    if target_root_resolved not in target.parents:
        raise HTTPException(403, "path escapes its configured root")

    deleted = False
    if target.exists():
        target.unlink()
        deleted = True
    hdr = target.with_name(target.name + ".hdr")
    if hdr.exists():
        hdr.unlink()

    return {"deleted": deleted}


@router.get("/assigned")
async def list_assigned(fruit_type: str, species_index: int, storage_day: int) -> dict:
    """Rehydrates which views are already assigned for this fruit/day, across
    all three modalities, by checking on disk for the deterministic
    `_renamed/...` filename each view would have if assigned. Without this,
    reopening a fruit an earlier session already finished would show every
    view as empty again, even though the copies (and now the row's
    rgb_files/thermal_files/hsi_files columns) already exist."""
    config = get_config()
    result: dict[str, dict[str, Optional[str]]] = {}
    for modality, views in VIEWS_BY_MODALITY.items():
        root = _modality_root(config, modality)
        by_view: dict[str, Optional[str]] = {v: None for v in views}
        if root is not None:
            dest_dir = root / "_renamed"
            if dest_dir.exists():
                for view in views:
                    stem = _stem(fruit_type, species_index, modality, storage_day, view)
                    match = next(
                        (c for c in dest_dir.glob(f"{stem}.*") if c.suffix.lower() != ".hdr"),
                        None,
                    )
                    if match is not None:
                        by_view[view] = str(match.relative_to(root)).replace("\\", "/")
        result[modality] = by_view
    return result
