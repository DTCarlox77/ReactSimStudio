from __future__ import annotations

import sys
from pathlib import Path


def _runtime_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", "")
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[3]


PROJECT_ROOT = _runtime_base_dir()
RESOURCES_DIR = (
    PROJECT_ROOT / "batch" / "resources"
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)
BENCHMARKS_DIR = RESOURCES_DIR / "benchmarks"
ICONS_DIR = RESOURCES_DIR / "icons"
DOCS_DIR = PROJECT_ROOT / "docs"

__all__ = [
    "BENCHMARKS_DIR",
    "DOCS_DIR",
    "ICONS_DIR",
    "PROJECT_ROOT",
    "RESOURCES_DIR",
]
