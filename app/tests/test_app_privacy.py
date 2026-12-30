"""No personal identifier and no path of the author's machine in the app or in the built site.

The identifiers themselves are never written in the repository. The test takes them from the
machine it runs on (the home folder, the e-mail of the git configuration) and, if the author
keeps one, from a private list: the file named by ``SPMM_PRIVATE_PATTERNS`` or
``docs/private/identifiers.txt`` (``docs/`` is ignored by git), one pattern per line. A failure
names the file and the kind of pattern, never the pattern.
"""

from __future__ import annotations

import os
import re
import subprocess
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
APP = REPO / "app"
BINARY = {".whl", ".zip", ".parquet", ".npz", ".png", ".jpg", ".ico", ".woff2"}
SKIPPED = {"node_modules", "__pycache__", ".pytest_cache", ".ruff_cache"}
GENERIC_USERS = {
    "runner",
    "root",
    "user",
    "ubuntu",
    "pyodide",
    "home",
    "users",
    "admin",
    "vscode",
    "codespace",
}
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
# Put together from pieces, so that this file does not hold what it looks for.
AT, USERS, HOME = "@", "Users", "home"
MACHINE_PATH = re.compile(
    rf"/{USERS}/[^/\s\"']+|[A-Za-z]:\\\\?{USERS}\\|/{HOME}/(?!pyodide\b)[A-Za-z0-9._-]+/"
)


def private_patterns() -> dict[str, str]:
    """kind -> pattern (lower case). Kinds are safe to print; patterns are not."""
    found: dict[str, str] = {}
    home = Path.home()
    if len(home.parts) > 2:
        found["the home folder of this machine"] = str(home).lower()
    if home.name.lower() not in GENERIC_USERS and len(home.name) >= 5:
        found["the user name of this machine"] = home.name.lower()
    try:
        done = subprocess.run(
            ["git", "config", "user.email"], cwd=REPO, capture_output=True, text=True, check=False
        )
        email = done.stdout.strip().lower()
    except OSError:
        email = ""
    if email and "noreply" not in email:
        found["the e-mail of the git configuration"] = email
    listed = os.environ.get("SPMM_PRIVATE_PATTERNS") or str(REPO / "docs" / "private" / "identifiers.txt")
    if Path(listed).is_file():
        lines = Path(listed).read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(l.strip().lower() for l in lines):
            if line and not line.startswith("#"):
                found[f"line {i + 1} of the private list"] = line
    return found


def app_texts() -> dict[str, str]:
    texts = {}
    for path in sorted(APP.rglob("*")):
        if path.is_file() and path.suffix not in BINARY and not SKIPPED & set(path.parts):
            texts[str(path.relative_to(REPO))] = path.read_text(encoding="utf-8", errors="replace")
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
                texts[f"dist/{version['archive']}:{name}"] = zf.read(name).decode("utf-8", errors="replace")
    return texts


def faults(texts: dict[str, str], patterns: dict[str, str]) -> list[str]:
    found = []
    for name, text in texts.items():
        lowered = text.lower()
        found += [f"{name}: holds {kind}" for kind, pattern in patterns.items() if pattern in lowered]
        if EMAIL.search(text):
            found.append(f"{name}: holds an e-mail address")
        if MACHINE_PATH.search(text):
            found.append(f"{name}: holds a path of somebody's machine")
    return found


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
