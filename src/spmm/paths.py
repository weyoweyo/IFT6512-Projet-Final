"""Filesystem locations used by the project."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW = DATA / "raw"
STATIC = DATA / "static"
PROCESSED = DATA / "processed"
RESULTS = ROOT / "results"
TABLES = RESULTS / "tables"
FIGURES = RESULTS / "figures"
RESEARCH_LOG = ROOT / "RESEARCH_LOG.md"
SELECTED = RESULTS / "selected.json"


def ensure(path: Path) -> Path:
    """Create a directory if needed and return it."""
    path.mkdir(parents=True, exist_ok=True)
    return path
