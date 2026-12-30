"""Value objects and interfaces between the pages and the adapters.

Pages and services depend on this module; ``bundle.py`` and ``engine.py`` implement it and
``wiring.py`` hands the implementations out. No interface has a period argument, a flag that
opens the test period or a method that writes: neither can be asked for through these doors.

The interfaces grow with the milestones of ``docs/plan-app.md``: ``Decisions`` holds the health
check now and gains the decision methods with the decision store.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:  # names for the reader; nothing heavy is imported with this module
    import numpy as np
    import pandas as pd


class PortError(RuntimeError):
    """A file or a package that the app needs is missing or is not the expected one."""


@dataclass(frozen=True)
class Frozen:
    """What the study froze before its single test run (``results/selected.json``)."""

    code_version: str  # version of the research code that produced every saved result
    settings: Mapping[str, object]
    frozen_at: str  # ISO time of the freeze


@dataclass(frozen=True)
class SolverCheck:
    """A small problem with a known answer, solved through the research package's own wrappers."""

    solver: str
    problem: str
    expected: float
    tolerance: float
    found: float | None = None
    solution: tuple[float, ...] = ()
    expected_solution: tuple[float, ...] = ()  # empty when the optimum is not unique
    seconds: float | None = None
    error: str | None = None

    @property
    def ok(self) -> bool:
        if self.error is not None or self.found is None:
            return False
        if abs(self.found - self.expected) > self.tolerance:
            return False
        if not self.expected_solution:
            return True
        return len(self.solution) == len(self.expected_solution) and all(
            abs(a - b) <= self.tolerance for a, b in zip(self.solution, self.expected_solution, strict=True)
        )


@dataclass(frozen=True)
class Capabilities:
    """What the research package can do where the app runs."""

    expected_code_version: str  # the frozen one
    code_version: str | None  # computed here from the files that are loaded; None if the import failed
    checks: tuple[SolverCheck, ...] = ()
    error: str | None = None  # why the package could not be loaded

    @property
    def code_matches(self) -> bool:
        return self.code_version is not None and self.code_version == self.expected_code_version

    @property
    def can_solve(self) -> bool:
        """The lab may run: the frozen code is loaded and both solvers return the known answers."""
        checked = bool(self.checks) and all(c.ok for c in self.checks)
        return self.error is None and self.code_matches and checked


@dataclass(frozen=True)
class BundleFile:
    """One file of the results bundle, as the manifest describes it."""

    sha256: str
    bytes: int
    rows: int | None  # None for a file that is not a table
    columns: tuple[str, ...]
    recomputable: bool  # False as soon as the file holds results of the test period
    sources: tuple[str, ...]  # repository paths of the files it was built from


@dataclass(frozen=True)
class Manifest:
    """What the results bundle holds and which study it comes from."""

    schema: int
    code_version: str  # version of the research code that produced the results
    settings: Mapping[str, object]
    settings_hash: str
    hash: str  # hash of the manifest file, which holds the hash of every other file
    files: Mapping[str, BundleFile]


@dataclass(frozen=True)
class Stamp:
    """Says which code, settings and data a page, a download or a lab result comes from."""

    code_version: str
    commit: str  # commit of the files that are running, or "unknown"
    settings_hash: str | None = None
    manifest_hash: str | None = None

    def text(self) -> str:
        parts = [f"code version {self.code_version}"]
        if self.settings_hash:
            parts.append(f"settings {self.settings_hash}")
        if self.manifest_hash:
            parts.append(f"results bundle {self.manifest_hash}")
        parts.append(f"app commit {self.commit}")
        return " · ".join(parts)


class Results(Protocol):
    """The saved results of the study: a read-only copy, checked against its manifest when read.

    Every method raises :class:`PortError` for a file that is missing, unknown or changed.
    """

    def manifest(self) -> Manifest: ...

    def table(self, name: str) -> pd.DataFrame:
        """A table by its name without suffix, for example ``runs`` or ``tables/table8_test``."""
        ...

    def arrays(self, name: str) -> Mapping[str, np.ndarray]: ...

    def facts(self, name: str) -> dict: ...

    def faults(self) -> list[str]:
        """Read every file once and name each one that cannot be used."""
        ...


class Decisions(Protocol):
    """The research package, seen from the pages."""

    def frozen(self) -> Frozen:
        """The frozen settings. Cheap: the research package is not imported."""
        ...

    def capabilities(self) -> Capabilities:
        """Load the research package and check it. Slow the first time (imports, two small solves)."""
        ...
