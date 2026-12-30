"""Tests of the demo app.

    uv run --with-requirements app/requirements.txt pytest app/tests -q

Tests marked ``data`` need the saved results and the prepared data of the study, which are not in
git; they are skipped without them (in CI). Every other test runs everywhere.
The file names start with ``test_app_`` so that they never collide with the study's own tests.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
APP = REPO / "app"
for folder in (APP, APP / "tools"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

NEEDED = (REPO / "results" / "e4" / "B1_test", REPO / "data" / "processed" / "panel.parquet")
HAVE_DATA = all(path.exists() for path in NEEDED)


def pytest_collection_modifyitems(config, items) -> None:
    skip = pytest.mark.skip(reason="the saved results or the prepared data of the study are not here")
    for item in items:
        if "data" in item.keywords and not HAVE_DATA:
            item.add_marker(skip)


@pytest.fixture(scope="session")
def repo() -> Path:
    return REPO


@pytest.fixture(scope="session")
def site(tmp_path_factory):
    """The built site in a temporary folder: (folder, content of version.json)."""
    import build_site

    out = tmp_path_factory.mktemp("site") / "dist"
    return out, build_site.build(out)
