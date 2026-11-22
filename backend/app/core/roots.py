"""Small helper so every route that needs a configured folder fails the same
clear way — "not configured, set it in Settings" — instead of a raw 500 or,
worse, silently falling back to some guessed path."""
from __future__ import annotations

from pathlib import Path

from fastapi import HTTPException


def require_root(value: str | None, field_label: str) -> Path:
    if not value:
        raise HTTPException(400, f"{field_label} is not configured yet — set it on the Settings screen.")
    path = Path(value)
    if not path.exists():
        raise HTTPException(400, f"{field_label} is set to '{value}' but that folder doesn't exist.")
    return path


def optional_root(value: str | None) -> Path | None:
    if not value:
        return None
    path = Path(value)
    return path if path.exists() else None
