"""Adapter 2: the one door to the research package ``spmm``. No other part of the app imports it.

``spmm`` and its solvers are imported on first use, so the pages that only read saved results never
load them and cannot be broken by them. The package is used as it is: this adapter adds no model,
writes no file and has no way to reach the test period.

* ``health.py``   which code is loaded where the app runs, and two problems with a known answer;
* ``stored.py``   a week of the decision store, seen by the study's methods as a week of the study;
* ``history.py``  the study's own engine, on a machine that has the prepared data.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from time import perf_counter
from types import MappingProxyType

from .. import paths
from ..ports import (
    STUDY,
    Capabilities,
    Decision,
    DecisionDate,
    DecisionRequest,
    Frozen,
    PortError,
    Results,
    SavedDecision,
)

LAST_DAY = "2019-12-31"  # the last day of validation: nothing that the lab uses is later


class EngineAdapter:
    """Implements :class:`spmm_app.ports.Decisions`.

    ``store`` is the results bundle, which holds the decision store. With ``history`` the study's own
    engine is used when the prepared data are on this machine; the public site never has them.
    """

    def __init__(self, store: Results | None = None, root: Path = paths.ROOT, history: bool = True) -> None:
        self._store = store
        self._root = root
        self._use_history = history
        self._frozen: Frozen | None = None
        self._capabilities: Capabilities | None = None
        self._stored = None
        self._history = None

    # ------------------------------------------------------------------ the frozen settings
    def frozen(self) -> Frozen:
        if self._frozen is None:
            file = self._root / "results" / "selected.json"
            try:
                data = json.loads(file.read_text(encoding="utf-8"))
                self._frozen = Frozen(
                    code_version=str(data["code_version"]),
                    settings=MappingProxyType(dict(data["settings"])),
                    frozen_at=str(data["frozen_at"]),
                )
            except (OSError, ValueError, KeyError) as exc:
                raise PortError(f"results/selected.json cannot be read ({type(exc).__name__})") from exc
        return self._frozen

    # ------------------------------------------------------------------ the health check
    def capabilities(self) -> Capabilities:
        if self._capabilities is None:
            expected = self.frozen().code_version
            from .health import describe, lp_check, qp_check

            try:
                found = self._code_version()
            except Exception as exc:  # a diagnosis reports every failure (a missing wheel, a wrong tree)
                self._capabilities = Capabilities(expected, None, (), describe(exc))
            else:
                checks = (lp_check(), qp_check())
                self._capabilities = Capabilities(expected, found, checks, None, self._has_history())
        return self._capabilities

    def _load(self) -> None:
        """Import the research package from this tree, and refuse any other copy."""
        src = self._root / "src"
        if str(src) not in sys.path:
            sys.path.insert(0, str(src))
        import spmm

        if Path(spmm.__file__).resolve().parents[1] != src.resolve():
            raise PortError("another copy of the package spmm is already loaded in this process")

    def _code_version(self) -> str:
        self._load()
        from spmm.experiments.common import code_version

        return code_version()

    # ------------------------------------------------------------------ decisions
    def dates(self) -> tuple[DecisionDate, ...]:
        return self._source().dates()

    def saved(self, date: str, method: str) -> SavedDecision:
        return self._decision_store().saved(date, method)

    def decide(self, request: DecisionRequest) -> Decision:
        source = self._source()
        from spmm.methods import make

        saved = self._decision_store().saved(request.date, request.method) if request.start == STUDY else None
        nav = request.nav or (saved.nav if saved else source.fund_nav)
        engine, j = source.engine(request, nav)
        x0, state = source.empty_book(), {}
        if saved is not None:
            x0 = saved.start.copy()
            if saved.allocation is not None:  # already drifted to this day: no time has passed since
                state = {"ms_w": saved.allocation.tolist(), "ms_j": j}
        week = engine.week(j, nav, x0, state)
        start = perf_counter()
        out = make(request.method).solve(week)
        seconds = perf_counter() - start

        inputs = week.inputs()  # under the limits of the fund, whatever cap the method gave itself
        return Decision(
            request=request,
            source=source.name,
            nav=float(nav),
            start=x0,
            book=out.x,
            forecast=inputs.alpha,
            unit_cost=inputs.c,
            short_fee=inputs.f,
            trade_cap=inputs.limits.vbar,
            position_cap=inputs.xbar_eff,
            usage_before=inputs.limits.usage(x0),
            usage=inputs.limits.usage(out.x),
            leverage_limit=float(inputs.limits.leverage_cap),
            info=MappingProxyType(dict(out.info)),
            seconds=seconds,
        )

    # ------------------------------------------------------------------ where the inputs come from
    def _source(self):
        """The study's engine when the data are here, the decision store otherwise."""
        if not self.capabilities().can_solve:
            raise PortError("no model can be solved here: the research code or a solver is not as expected")
        return self._the_history() if self._has_history() else self._decision_store()

    def _decision_store(self):
        if self._stored is None:
            if self._store is None:
                raise PortError("no decision store was given to the engine")
            if self._store.manifest().code_version != self.frozen().code_version:
                raise PortError("the decision store was built with another version of the research code")
            self._load()
            from .stored import DecisionStore

            self._stored = DecisionStore(self._store, dict(self.frozen().settings))
        return self._stored

    def _has_history(self) -> bool:
        return self._use_history and (self._root / "data" / "processed" / "panel.parquet").is_file()

    def _the_history(self):
        if self._history is None:
            self._load()
            from .history import History

            self._history = History(dict(self.frozen().settings), LAST_DAY)
        return self._history
