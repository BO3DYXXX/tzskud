"""Cross-platform configuration and path discovery for TZ Studio."""

from __future__ import annotations

import json
import os
import platform
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("TZ_STUDIO_DATA_DIR", str(BASE_DIR / "data")))
UPLOAD_DIR = DATA_DIR / "uploads"
EXPORT_DIR = DATA_DIR / "exports"
SAMPLES_DIR = DATA_DIR / "samples"
DB_PATH = DATA_DIR / "tz_studio.db"
SETTINGS_PATH = DATA_DIR / "settings.json"

ASSETS_DIR = BASE_DIR / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
LOGOS_DIR = ASSETS_DIR / "logos"
ILLUSTRATIONS_DIR = ASSETS_DIR / "illustrations"
STATIC_DIR = BASE_DIR / "static"
INPUT_DIR = BASE_DIR / "input"


def ensure_directories() -> None:
    """Create runtime data directories if they do not exist."""
    for folder in (DATA_DIR, UPLOAD_DIR, EXPORT_DIR, SAMPLES_DIR, FONTS_DIR):
        folder.mkdir(parents=True, exist_ok=True)


def get_font_dirs() -> list[str]:
    """Return existing font directories across Windows, macOS, and Linux."""
    candidates: list[Path] = [FONTS_DIR]
    system = platform.system()
    if system == "Windows":
        win_dir = Path(os.environ.get("WINDIR", r"C:\Windows"))
        candidates.append(win_dir / "Fonts")
    elif system == "Darwin":
        candidates.extend([
            Path("/System/Library/Fonts"),
            Path("/Library/Fonts"),
            Path.home() / "Library" / "Fonts",
        ])
    else:
        candidates.extend([
            Path("/usr/share/fonts"),
            Path("/usr/local/share/fonts"),
            Path.home() / ".local" / "share" / "fonts",
        ])
    return [str(p) for p in candidates if p.exists()]


def load_settings() -> dict:
    """Load persisted local settings (e.g., custom ODA File Converter path)."""
    ensure_directories()
    if SETTINGS_PATH.exists():
        try:
            return json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_settings(updates: dict) -> dict:
    """Merge and persist local settings."""
    current = load_settings()
    current.update(updates)
    ensure_directories()
    SETTINGS_PATH.write_text(
        json.dumps(current, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return current
