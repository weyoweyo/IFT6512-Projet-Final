"""Find personal identifiers and paths of somebody's machine in a set of texts.

Used by the tests of the app and by the bundle build. The identifiers themselves are never
written in the repository: they are taken from the machine that runs the check (the home folder,
the e-mail of the git configuration) and, if the author keeps one, from a private list: the file
named by ``SPMM_PRIVATE_PATTERNS`` or ``docs/private/identifiers.txt`` (``docs/`` is ignored by
git), one pattern per line. A fault names the file and the kind of pattern, never the pattern.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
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
