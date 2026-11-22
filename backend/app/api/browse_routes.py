"""File browser + image/video preview over the real (messy) photo folders.

Two ways in, both always available (per the brief — "a simple file list or
tree is enough", auto-guess is a convenience layered on top, never a
requirement to get right):
  - /session-folders  auto-guesses which subfolder(s) hold a given date,
                       by storage_day number and by literal ISO date.
  - /tree              plain manual folder navigation, one level at a time.
/preview streams a file for display, converting HEIC to JPEG on the fly
(browsers can't render HEIC natively) and never rendering .bil/.hdr (HSI
cubes) as anything but a filename.
"""
from __future__ import annotations

import io
from datetime import date as date_type
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, Response

from app.core.config import get_config
from app.core.roots import optional_root
from app.services import photo_browser_service as pbs
from app.services.storage_day import compute_storage_day

router = APIRouter(prefix="/api/browse", tags=["browse"])

Modality = Literal["rgb", "thermal", "hsi"]

# Reassigning a view (e.g. fixing a misclassified fruit) copies the new
# source onto the SAME deterministic `_renamed/...` filename — the preview
# URL for that view never changes when the file behind it does. Without an
# explicit no-store here, the browser has no reason to ever ask again once
# it's cached that URL once, so a corrected photo can silently keep showing
# the old (wrong) one after reassignment, even across a refresh. This is a
# local single-operator tool, so the caching upside isn't worth that risk.
NO_CACHE_HEADERS = {"Cache-Control": "no-store, must-revalidate", "Pragma": "no-cache"}


def _modality_root(config, modality: Modality) -> Path | None:
    value = {
        "rgb": config.rgb_photo_root,
        "thermal": config.thermal_photo_root,
        "hsi": config.hsi_photo_root,
    }[modality]
    return optional_root(value)


@router.get("/session-folders")
async def session_folders(session_date: date_type, fruit_type: str | None = None) -> dict:
    config = get_config()
    storage_day = compute_storage_day(config.study_start_date, session_date)
    out: dict = {}
    for modality in ("rgb", "thermal", "hsi"):
        root = _modality_root(config, modality)
        if root is None:
            out[modality] = {"configured": False, "guesses": [], "root_tree": []}
            continue
        search_root = root
        if modality == "hsi" and fruit_type:
            species_dir = next((p for p in root.iterdir() if p.is_dir() and p.name.lower() == fruit_type.lower()), None)
            search_root = species_dir if species_dir else root
        guesses = pbs.guess_folders_for_session(search_root, session_date, storage_day)
        out[modality] = {
            "configured": True,
            "search_root": str(search_root.relative_to(root)) if search_root != root else "",
            "guesses": [
                {"relative_path": g.relative_path, "matched_by": g.matched_by,
                 "entries": [e.__dict__ for e in g.entries]}
                for g in guesses
            ],
            "root_tree": pbs.list_root_tree(root),
        }
    return {"session_date": session_date.isoformat(), "storage_day": storage_day, "modalities": out}


@router.get("/tree")
async def tree(modality: Modality, path: str = "") -> dict:
    config = get_config()
    root = _modality_root(config, modality)
    if root is None:
        raise HTTPException(400, f"{modality} photo root is not configured yet — set it on the Settings screen.")
    if not path:
        return {"entries": [], "folders": pbs.list_root_tree(root)}
    try:
        entries = pbs.browse_subfolder(root, path)
    except ValueError:
        raise HTTPException(403, "path escapes the configured root")
    return {"entries": [e.__dict__ for e in entries], "folders": []}


def _resolve_and_validate(config, modality: Modality, relative_path: str) -> Path:
    root = _modality_root(config, modality)
    if root is None:
        raise HTTPException(400, f"{modality} photo root is not configured yet.")
    target = (root / relative_path).resolve()
    root_resolved = root.resolve()
    if root_resolved not in target.parents and target != root_resolved:
        raise HTTPException(403, "path escapes the configured root")
    if not target.exists() or not target.is_file():
        raise HTTPException(404, "file not found")
    return target


@router.get("/preview")
async def preview(modality: Modality, path: str = Query(...)):
    config = get_config()
    target = _resolve_and_validate(config, modality, path)
    ext = target.suffix.lower()

    if ext in pbs.HSI_EXTS:
        raise HTTPException(415, "HSI cube files are not rendered as images — filename/size only.")

    if ext in pbs.IMAGE_EXTS:
        return FileResponse(target, headers=NO_CACHE_HEADERS)

    if ext in pbs.VIDEO_EXTS:
        media_type = "video/quicktime" if ext == ".mov" else "video/mp4"
        return FileResponse(target, media_type=media_type, headers=NO_CACHE_HEADERS)

    if ext in pbs.HEIC_EXTS:
        try:
            from PIL import Image
            import pillow_heif
            pillow_heif.register_heif_opener()
        except ImportError:
            raise HTTPException(500, "HEIC support isn't installed on the server (pillow-heif missing).")
        img = Image.open(target)
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="JPEG", quality=88)
        return Response(content=buf.getvalue(), media_type="image/jpeg", headers=NO_CACHE_HEADERS)

    raise HTTPException(415, f"unsupported file type: {ext}")
