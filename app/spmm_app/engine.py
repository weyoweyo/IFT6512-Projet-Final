"""Adapter 2: the one door to the research package ``spmm``. No other module imports it.

``spmm`` and its solvers are imported on first use, so the pages that only read saved results
never load them and cannot be broken by them. The package is used as it is: this module adds
no model and changes no setting, writes no file and has no way to reach the test period.

For now it holds the health check: which code is loaded where the app runs, and whether the two
solvers return the known answers of two small problems (memo 21, test plan).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import MappingProxyType

from . import paths
from .ports import Capabilities, Frozen, PortError, SolverCheck

LP_PROBLEM = "minimize −x − y subject to x + y ≤ 1, x ≥ 0, y ≥ 0"
QP_PROBLEM = "minimize ½(x² + y²) subject to x + y = 1"


class EngineAdapter:
    """Implements :class:`spmm_app.ports.Decisions`."""

    def __init__(self, root: Path = paths.ROOT) -> None:
        self._root = root
        self._frozen: Frozen | None = None
        self._capabilities: Capabilities | None = None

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
            try:
                found = self._code_version()
            except Exception as exc:  # a diagnosis reports every failure (a missing wheel, a wrong tree)
                self._capabilities = Capabilities(expected, None, (), _describe(exc))
            else:
                self._capabilities = Capabilities(expected, found, (_lp_check(), _qp_check()), None)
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


def _describe(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {exc}"


def _lp_check() -> SolverCheck:
    """HiGHS through ``spmm.models``: the optimal value is −1 (the optimal point is not unique)."""
    check = SolverCheck("HiGHS (linear program)", LP_PROBLEM, expected=-1.0, tolerance=1e-9)
    try:
        from spmm.models.build import ModelBuilder
        from spmm.models.solve import solve_lp

        lp = ModelBuilder()
        x = lp.add_vars("x", 2, lb=0.0, cost=[-1.0, -1.0])
        row = lp.add_rows("budget", 1, hi=1.0)
        lp.add_block(row, x, [[1.0, 1.0]])
        res = solve_lp(lp.build())
    except Exception as exc:  # reported on the page, never raised
        return _failed(check, exc)
    return _solved(check, res)


def _qp_check() -> SolverCheck:
    """Clarabel through ``spmm.models``: x = y = ½ and the optimal value is ¼."""
    check = SolverCheck(
        "Clarabel (quadratic program)", QP_PROBLEM, 0.25, tolerance=1e-6, expected_solution=(0.5, 0.5)
    )
    try:
        import numpy as np
        import scipy.sparse as sp

        from spmm.models.solve import solve_qp

        P, q = sp.identity(2, format="csc"), np.zeros(2)
        A_eq, b_eq = sp.csc_matrix([[1.0, 1.0]]), np.ones(1)
        free = np.full(2, np.inf)
        res = solve_qp(P, q, A_eq, b_eq, None, None, -free, free)
    except Exception as exc:  # reported on the page, never raised
        return _failed(check, exc)
    return _solved(check, res)


def _solved(check: SolverCheck, res) -> SolverCheck:
    return SolverCheck(
        check.solver,
        check.problem,
        check.expected,
        check.tolerance,
        found=float(res.obj),
        solution=tuple(float(v) for v in res.x),
        expected_solution=check.expected_solution,
        seconds=float(res.time),
    )


def _failed(check: SolverCheck, exc: BaseException) -> SolverCheck:
    return SolverCheck(
        check.solver,
        check.problem,
        check.expected,
        check.tolerance,
        expected_solution=check.expected_solution,
        error=_describe(exc),
    )
