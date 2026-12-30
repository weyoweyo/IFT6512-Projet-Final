"""No personal identifier and no path of the author's machine in the app, the bundle or the built site.

The check itself is ``app/tools/privacy.py``; here it is run on every text the app ships, and on
planted samples.
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pandas as pd
import pytest

from privacy import AT, HOME, USERS, faults, private_patterns

REPO = Path(__file__).resolve().parents[2]
APP = REPO / "app"
BINARY = {".whl", ".zip", ".npz", ".png", ".jpg", ".ico", ".woff2"}
SKIPPED = {"node_modules", "__pycache__", ".pytest_cache", ".ruff_cache"}


def as_text(name: str, data: bytes) -> str:
    """The text of a file; for a Parquet table its cells, since the file itself is compressed."""
    if name.endswith(".parquet"):
        return pd.read_parquet(io.BytesIO(data)).to_csv()
    return data.decode("utf-8", errors="replace")


def app_texts() -> dict[str, str]:
    texts = {}
    for path in sorted(APP.rglob("*")):
        if path.is_file() and path.suffix not in BINARY and not SKIPPED & set(path.parts):
            texts[str(path.relative_to(REPO))] = as_text(path.name, path.read_bytes())
    return texts


def site_texts(out: Path, version: dict) -> dict[str, str]:
    texts = {
        f"dist/{path.relative_to(out)}": path.read_text(encoding="utf-8", errors="replace")
        for path in sorted(out.rglob("*"))
        if path.is_file() and path.suffix not in BINARY
    }
    with zipfile.ZipFile(out / version["archive"]) as zf:
        for name in zf.namelist():
            if Path(name).suffix not in BINARY:
                texts[f"dist/{version['archive']}:{name}"] = as_text(name, zf.read(name))
    return texts


def test_the_app_holds_no_identifier() -> None:
    texts = app_texts()
    assert len(texts) > 15
    assert faults(texts, private_patterns()) == []


def test_the_built_site_holds_no_identifier(site) -> None:
    out, version = site
    texts = site_texts(out, version)
    assert any(":src/spmm/" in name for name in texts) and "dist/version.json" in texts
    assert faults(texts, private_patterns()) == []


PLANTED = [
    f"built by someone{AT}example.org",
    f"source: /{USERS}/someone/project/app/x.py",
    f"cache at /{HOME}/someone/.cache/x",
    f"C:\\{USERS}\\someone\\x",
    "the private-token is here",
]


@pytest.mark.parametrize("text", PLANTED)
def test_a_planted_identifier_is_caught(text: str) -> None:
    assert faults({"planted.txt": text}, {"a planted pattern": "private-token"}) != []


@pytest.mark.parametrize(
    "text",
    [
        "https://cdn.jsdelivr.net/npm/@stlite/browser@1.16.0/build/stlite.js",
        f"files live under /{HOME}/pyodide/app in the browser",
        "playwright-core@1.66.1",
        "x @ y and a@b",
    ],
)
def test_ordinary_text_is_not_a_fault(text: str) -> None:
    assert faults({"plain.txt": text}, {"a planted pattern": "private-token"}) == []
