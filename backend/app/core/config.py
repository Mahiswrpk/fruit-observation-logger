"""App configuration.

Loaded from data/app_state/config.json on disk. This holds only where the
real study data lives on disk and small operational knobs — never research
data itself. Every folder is independently configurable and starts unset:
the app refuses to guess a real researcher's personal folder layout, and
never silently defaults to writing into a spreadsheet it wasn't explicitly
pointed at (see Settings screen).
"""
from __future__ import annotations

import json
from pathlib import Path
from threading import Lock

from pydantic import BaseModel

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = PROJECT_ROOT / "data"
CONFIG_PATH = DATA_DIR / "app_state" / "config.json"


class AppConfig(BaseModel):
    # Independently configurable roots — "File locations aren't fixed yet"
    # per the study brief, so none of these are hardcoded. All unset by
    # default; the UI shows a clear "not configured" state until set.
    rgb_photo_root: str | None = None
    thermal_photo_root: str | None = None
    hsi_photo_root: str | None = None
    sensor_log_root: str | None = None
    excel_root: str | None = None
    fruit_metadata_path: str | None = None

    disk_free_space_warning_gb: float = 2.0
    sensor_match_window_minutes: float = 15.0  # never silently match beyond this without a flag
    study_start_date: str | None = None  # first session_date ever collected; used to derive storage_day


class ConfigStore:
    """Thread-safe read/write access to the single app config file."""

    def __init__(self, path: Path = CONFIG_PATH) -> None:
        self._path = path
        self._lock = Lock()
        self._config: AppConfig | None = None

    def load(self) -> AppConfig:
        with self._lock:
            if self._config is not None:
                return self._config
            if self._path.exists():
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                self._config = AppConfig(**raw)
            else:
                self._config = AppConfig()
                self._persist(self._config)
            return self._config

    def update(self, **changes) -> AppConfig:
        with self._lock:
            current = self._config or self.load()
            updated = current.model_copy(update=changes)
            self._persist(updated)
            self._config = updated
            return updated

    def _persist(self, config: AppConfig) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self._path.with_suffix(".tmp")
        tmp_path.write_text(config.model_dump_json(indent=2), encoding="utf-8")
        tmp_path.replace(self._path)


config_store = ConfigStore()


def get_config() -> AppConfig:
    return config_store.load()


def get_data_dir() -> Path:
    return DATA_DIR
