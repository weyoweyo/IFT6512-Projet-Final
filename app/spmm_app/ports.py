"""Value objects and interfaces between the pages and the adapters.

Pages and services depend on this module; ``bundle.py`` and the package ``engine`` implement it and
``wiring.py`` hands the implementations out. No interface has a period argument, a flag that
opens the test period or a method that writes: neither can be asked for through these doors.

A request of the lab checks itself when it is made: a value outside its range, such as a cost
multiplier of zero, cannot be written down, so no adapter has to refuse it.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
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
    history: bool = False  # the prepared market data are on this machine (never on the public site)

    @property
    def code_matches(self) -> bool:
        return self.code_version is not None and self.code_version == self.expected_code_version

    @property
    def can_solve(self) -> bool:
        """The lab may run: the frozen code is loaded and both solvers return the known answers."""
        checked = bool(self.checks) and all(c.ok for c in self.checks)
        return self.error is None and self.code_matches and checked


# ------------------------------------------------------------------------------ the lab
CASH, STUDY = "cash", "study"  # the book before the decision: none, or the study's own book of that week
SLEEVE_COUNT = 5


@dataclass(frozen=True)
class Range:
    """Any number from ``low`` to ``high``."""

    low: float
    high: float

    def holds(self, value: object) -> bool:
        number = isinstance(value, int | float) and not isinstance(value, bool)
        return number and self.low <= value <= self.high  # false for a missing number


# What a visitor may change, and how far (memo 20 §4). The costs can be scaled and never removed.
KNOBS: Mapping[str, Range | tuple] = MappingProxyType(
    {
        "theta": Range(0.25, 1.0),  # scale of the forecast
        "sleeve_weights": Range(0.0, 2.0),  # one number per sleeve
        "lam": Range(0.0, 0.2),  # weight of CVaR in SP-CVaR and SP-MS
        "lam_mv": Range(1.0, 50.0),  # risk aversion of B3
        "lam_ms": Range(0.0, 0.2),  # weight of CVaR in the tree of SP-MS
        "beta": Range(0.90, 0.99),  # level of CVaR
        "eps": Range(0.005, 0.10),  # chance of a broken limit that CC accepts
        "cc_form": ("A", "B"),
        "n": (50, 100, 250),  # scenarios of B2, SP, SP-CVaR and SP-MS
        "n_chance": (50, 100, 250),  # scenarios of CC
        "H": (1, 2, 3, 4),  # weeks of the tree
        "tree_no": tuple(range(1, 21)),
        "cap_from_tree": (True, False),
        "leverage": Range(2.0, 6.0),  # leverage limit of the fund
        "trade_share": Range(0.05, 0.25),  # trade cap, as a share of the daily volume
        "cost_multiplier": Range(0.5, 3.0),
    }
)
FUND_SIZE = Range(10e6, 5e9)  # dollars


@dataclass(frozen=True)
class DecisionRequest:
    """One weekly decision to solve. ``changes`` holds only what differs from the frozen settings."""

    date: str  # decision day, YYYY-MM-DD
    method: str
    start: str = CASH
    nav: float | None = None  # fund size; None: $100M from cash, the study's NAV with its own book
    changes: tuple[tuple[str, object], ...] = ()

    def __post_init__(self) -> None:
        if self.start not in (CASH, STUDY):
            raise PortError(f"unknown starting book {self.start!r}")
        _check_size(self.nav)
        object.__setattr__(self, "changes", _checked(self.changes))

    @classmethod
    def of(
        cls, date: str, method: str, start: str = CASH, nav: float | None = None, **changes
    ) -> DecisionRequest:
        return cls(date, method, start, nav, tuple(changes.items()))

    def key(self, code_version: str) -> str:
        """Names the answer: the same code and the same request give the same decision."""
        content = [code_version, self.date, self.method, self.start, self.nav, self.changes]
        return hashlib.sha256(json.dumps(content, separators=(",", ":")).encode()).hexdigest()[:16]


def _check_size(nav: float | None) -> None:
    if nav is not None and not FUND_SIZE.holds(nav):
        raise PortError(f"the fund size {nav!r} is outside {FUND_SIZE.low:g} to {FUND_SIZE.high:g}")


def _checked(changes: tuple[tuple[str, object], ...]) -> tuple[tuple[str, object], ...]:
    """The changes in a fixed order; an unknown setting or a value outside its range is refused."""
    for name, value in changes:
        if name not in KNOBS:
            raise PortError(f"{name} is not something the lab can change")
        if not _allowed(name, value):
            raise PortError(f"{name} = {value!r} is outside what the lab allows")
    if len(dict(changes)) != len(changes):
        raise PortError("a setting is given twice")
    return tuple(sorted(changes))


def _allowed(name: str, value: object) -> bool:
    allowed = KNOBS[name]
    if name == "sleeve_weights":
        return (
            isinstance(value, tuple) and len(value) == SLEEVE_COUNT and all(allowed.holds(v) for v in value)
        )
    if isinstance(allowed, Range):
        return allowed.holds(value)
    return any(type(value) is type(a) and value == a for a in allowed)


@dataclass(frozen=True)
class DecisionDate:
    """A decision day that the lab can solve."""

    date: str
    vix: float  # at the close of that day
    stressed: bool  # VIX at or above the threshold of the study
    kind: str  # "calm" or "stress" for the 24 dates of the report's experiments, "" for another day


@dataclass(frozen=True, eq=False)
class SavedDecision:
    """What the study did on a stored date, and what the frozen settings give from cash at $100M."""

    date: str
    method: str
    nav: float  # of the study's own run that week
    start: np.ndarray  # (30,) its book before the decision, in shares of NAV
    book: np.ndarray  # (30,) the book it chose
    from_cash: np.ndarray  # (30,) the book of the frozen settings when the fund holds only cash
    allocation: np.ndarray | None  # (6,) SP-MS only: cash and sleeves before the decision


@dataclass(frozen=True, eq=False)
class Decision:
    """A solved week. Books are in shares of NAV, in the order of the 30 instruments."""

    request: DecisionRequest
    source: str  # where the inputs came from
    nav: float
    start: np.ndarray
    book: np.ndarray
    forecast: np.ndarray  # expected weekly excess return of each instrument, before costs
    unit_cost: np.ndarray  # cost per unit traded that the models see
    short_fee: np.ndarray  # weekly fee per unit of a short ETF position
    trade_cap: np.ndarray
    position_cap: np.ndarray
    usage_before: np.ndarray  # (24,) share of each limit used by the starting book
    usage: np.ndarray  # (24,) and by the new one, under the limits of the fund
    leverage_limit: float
    seconds: float
    info: Mapping[str, object] = field(default_factory=dict)  # what the method itself reports

    @property
    def trades(self) -> np.ndarray:
        return self.book - self.start


@dataclass(frozen=True, eq=False)
class Judged:
    """A solved book on the scenarios of its week, by the same rule for every method."""

    loss: np.ndarray  # (N,) loss of the week, today's costs and the cheapest forced trades included
    broken: np.ndarray  # (N,) whether the scenario breaks a limit before any forced trade
    stuck: np.ndarray  # (N,) whether a limit stays broken after the forced trades
    terms: Mapping[str, float]  # the parts of the method's own objective, in basis points of NAV


@dataclass(frozen=True)
class Information:
    """What planning for every scenario, and knowing the right one, would be worth. Basis points of NAV.

    Each of ``rp``, ``eev`` and ``ws`` is an expected loss, costs included: a negative one is a gain.
    """

    scenarios: int
    lam: float
    rp: float  # the book of SP: one book for all the scenarios
    eev: float  # the book of the average scenario (B2), judged on all the scenarios
    ws: float  # one book per scenario, as if the week were known
    vss: float  # eev - rp
    evpi: float  # rp - ws
    vss_lam: float | None  # the same as vss when CVaR has a price; None without one
    distance: float  # sum of the differences between the books of rp and eev, in multiples of NAV


# ------------------------------------------------------------------------------ backtests of the lab
FIRST_DAY, LAST_DAY = "2013-01-01", "2019-12-31"  # nothing that the lab uses is later
SHORTEST = 4  # weeks


@dataclass(frozen=True)
class BacktestRequest:
    """``weeks`` weekly decisions in a row, from the decision day ``date``; the fund starts in cash.

    There is no way to ask for the test years: a first day outside 2013-2019 is refused here, and a
    window that would end later is refused by the adapter, which knows the calendar.
    """

    date: str  # first decision day, YYYY-MM-DD
    weeks: int
    method: str
    nav: float | None = None  # fund size at the start; None: the $100M of the study
    changes: tuple[tuple[str, object], ...] = ()

    def __post_init__(self) -> None:
        if not FIRST_DAY <= self.date <= LAST_DAY:
            raise PortError(f"{self.date} is not a day of the validation years, {FIRST_DAY} to {LAST_DAY}")
        if isinstance(self.weeks, bool) or not isinstance(self.weeks, int) or self.weeks < SHORTEST:
            raise PortError(f"a backtest of the lab has at least {SHORTEST} weeks")
        _check_size(self.nav)
        object.__setattr__(self, "changes", _checked(self.changes))

    @classmethod
    def of(cls, date: str, weeks: int, method: str, nav: float | None = None, **changes) -> BacktestRequest:
        return cls(date, weeks, method, nav, tuple(changes.items()))

    @property
    def as_in_the_study(self) -> bool:
        return self.nav is None and not self.changes


@dataclass(frozen=True, eq=False)
class Run:
    """A backtest, as far as it has come. A further week gives a new object and leaves this one as it is."""

    request: BacktestRequest
    days: tuple[str, ...] = ()  # the start, then the day on which each week ends
    nav: tuple[float, ...] = ()  # value of the fund at the close of these days, in dollars
    parts: tuple[object, ...] = ()  # one result of the study's engine per week; only the adapter opens them

    @property
    def done(self) -> int:
        return len(self.parts)

    @property
    def finished(self) -> bool:
        return self.done == self.request.weeks


@dataclass(frozen=True, eq=False)
class Measured:
    """What a run gave, by the study's own measures."""

    measures: Mapping[str, float]
    weekly: pd.DataFrame  # one row per decision; the return is missing in the last one, as in the study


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

    def comes_from(self, frozen: Frozen) -> bool:
        """Whether these results were made by the code and with the settings that the study froze."""
        settings = {k: "inf" if v == float("inf") else v for k, v in frozen.settings.items()}
        return self.code_version == frozen.code_version and dict(self.settings) == settings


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

    def dates(self) -> tuple[DecisionDate, ...]:
        """The days that can be solved here: 24 on the public site, every one of 2013–2019 with the data."""
        ...

    def saved(self, date: str, method: str) -> SavedDecision:
        """What the study decided on one of the 24 stored dates."""
        ...

    def decide(self, request: DecisionRequest) -> Decision:
        """Solve one week with the study's own model. Blocks until the solver is done."""
        ...

    def judge(self, decision: Decision, n: int) -> Judged:
        """Follow a solved book through ``n`` scenarios of its week."""
        ...

    def information(self, request: DecisionRequest) -> Information:
        """VSS and EVPI of a week, from the starting book of the request. About ``n`` small solves."""
        ...

    def every_week(self) -> bool:
        """Whether ``dates`` gives every decision of 2013-2019. Cheap: nothing is imported."""
        ...

    def backtests(self) -> Backtests:
        """The weekly loop. Raises :class:`PortError` where the market history is missing."""
        ...


class Backtests(Protocol):
    """The weekly loop of the study, one week per call, on the validation years."""

    def weeks(self) -> tuple[DecisionDate, ...]:
        """Every decision day of 2013-2019."""
        ...

    def step(self, run: Run) -> Run:
        """One more week. The first call puts the fund in cash. ``run`` itself does not change."""
        ...

    def measured(self, run: Run) -> Measured:
        """The study's measures over the weeks done so far."""
        ...

    def difference(self, one: Measured, other: Measured) -> tuple[float, float]:
        """Difference of the two Sharpe ratios and its p-value, by the test of the study."""
        ...

    def above_luck(self, run: Measured, trials: int, weekly_variance: float) -> float:
        """Deflated Sharpe ratio: how surely the ratio is above what so many trials give by luck."""
        ...
