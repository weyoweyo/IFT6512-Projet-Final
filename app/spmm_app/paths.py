"""Where the files are. The relative paths are the same in the repository and in the site archive."""

from __future__ import annotations

from pathlib import Path

APP = Path(__file__).resolve().parents[1]
ROOT = APP.parent
SRC = ROOT / "src"  # the frozen research package, shipped as it is
SELECTED = ROOT / "results" / "selected.json"  # the settings frozen by the study
BUNDLE = APP / "bundle"  # derived copy of the saved results (memo 19)
BUILD_INFO = APP / "build_info.json"  # written into the site archive by tools/build_site.py
