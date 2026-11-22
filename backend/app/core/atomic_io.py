"""Crash-safe file writes.

Every write goes to a `.tmp` sibling and is renamed into place, so a power
loss or crash mid-write can never leave a half-written file visible under its
real name (see ARCHITECTURE.md sec. 14, "Power loss mid-write").
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(path.name + ".tmp")
    with open(tmp_path, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, path)


def atomic_write_json(path: Path, data: Any) -> None:
    payload = json.dumps(data, indent=2, ensure_ascii=False, default=str).encode("utf-8")
    atomic_write_bytes(path, payload)


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def try_read_json(path: Path) -> tuple[Any | None, Exception | None]:
    """Read JSON, returning (None, error) instead of raising on corruption.

    Callers use this to quarantine corrupt files rather than crash on load
    (see ARCHITECTURE.md sec. 14, "Corrupted metadata JSON").
    """
    try:
        return read_json(path), None
    except (json.JSONDecodeError, OSError, UnicodeDecodeError) as exc:
        return None, exc


def quarantine_corrupted(path: Path, data_dir: Path) -> Path:
    import shutil
    from datetime import datetime, timezone

    quarantine_dir = data_dir / "app_state" / "crash_recovery" / "corrupted"
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = quarantine_dir / f"{stamp}_{path.name}"
    shutil.move(str(path), str(dest))
    return dest


def reconcile_orphaned_tmp_files(data_dir: Path) -> list[str]:
    """Startup recovery scan: any `*.tmp` left behind by an interrupted write
    is incomplete by definition (the rename never happened), so it's removed
    rather than promoted."""
    removed: list[str] = []
    for tmp_path in data_dir.rglob("*.tmp"):
        try:
            tmp_path.unlink()
            removed.append(str(tmp_path))
        except OSError:
            pass
    return removed


def check_free_space_gb(path: Path) -> float:
    usage = os.statvfs(path) if hasattr(os, "statvfs") else None
    if usage is not None:
        return (usage.f_bavail * usage.f_frsize) / (1024**3)
    import shutil

    return shutil.disk_usage(path).free / (1024**3)
