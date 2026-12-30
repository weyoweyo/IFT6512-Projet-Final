"""Where the app runs (a browser tab or a laptop) and which build it is.

Nothing here draws, computes a result or imports a solver. One code base serves both places,
so the whole package keeps the rules of the browser: no thread, no subprocess, no sleep, no
network call and no file written (``app/tests/test_app_rules.py`` checks them).
"""

from __future__ import annotations

import json
import platform
import sys
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

from . import paths

BROWSER = "browser"
LOCAL = "local"

# Packages whose versions decide what the app draws and solves.
PACKAGES = ("streamlit", "altair", "numpy", "pandas", "pyarrow", "scipy", "highspy", "clarabel", "pyyaml")


@dataclass(frozen=True)
class Runtime:
    kind: str  # BROWSER: Python compiled to WebAssembly in the visitor's tab. LOCAL: a Streamlit server
    python: str
    platform: str

    @property
    def in_browser(self) -> bool:
        return self.kind == BROWSER

    @property
    def label(self) -> str:
        if self.in_browser:
            return "this browser tab (Python compiled to WebAssembly)"
        return "a local Streamlit server"


@dataclass(frozen=True)
class Build:
    commit: str | None
    dirty: bool | None  # uncommitted changes when the site was built; None when it cannot be known here
    source: str  # "site build", "git checkout" or "unknown"

    @property
    def short(self) -> str:
        if not self.commit:
            return "unknown"
        return self.commit[:7] + (" with uncommitted changes" if self.dirty else "")


def current() -> Runtime:
    kind = BROWSER if sys.platform == "emscripten" else LOCAL
    return Runtime(kind, platform.python_version(), sys.platform)


def package_versions(names: tuple[str, ...] = PACKAGES) -> dict[str, str]:
    """Installed versions, read from the package metadata: nothing is imported."""
    found = {}
    for name in names:
        try:
            found[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            found[name] = "not installed"
    return found


def build(root: Path = paths.ROOT, info: Path = paths.BUILD_INFO) -> Build:
    """The site archive carries its commit; in a checkout the commit is read from ``.git``."""
    if info.is_file():
        data = json.loads(info.read_text(encoding="utf-8"))
        return Build(data.get("commit"), bool(data.get("dirty")), "site build")
    commit = _git_head(root)
    return Build(commit, None, "git checkout" if commit else "unknown")


def _git_head(root: Path) -> str | None:
    """Commit of the checked-out branch, read from the files of ``.git`` (a subprocess is not allowed)."""
    git = root / ".git"
    try:
        head = (git / "HEAD").read_text(encoding="utf-8").strip()
        if not head.startswith("ref: "):
            return head or None  # detached head: the file holds the commit
        ref = head[len("ref: ") :]
        loose = git / ref
        if loose.is_file():
            return loose.read_text(encoding="utf-8").strip() or None
        for line in (git / "packed-refs").read_text(encoding="utf-8").splitlines():
            if line.endswith(" " + ref):
                return line.split(" ", 1)[0]
    except OSError:
        return None
    return None
