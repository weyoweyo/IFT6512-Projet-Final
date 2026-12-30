"""Tests of the demo app.

    uv run --with-requirements app/requirements.txt pytest app/tests -q

Nothing here needs the market data or the saved results of the study: every test runs in CI.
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


@pytest.fixture(scope="session")
def repo() -> Path:
    return REPO


@pytest.fixture(scope="session")
def site(tmp_path_factory):
    """The built site in a temporary folder: (folder, content of version.json)."""
    import build_site

    out = tmp_path_factory.mktemp("site") / "dist"
    return out, build_site.build(out)
