"""The health check: do the two solvers return the known answers of two small problems (memo 21)?"""

from __future__ import annotations

from ..ports import SolverCheck

LP_PROBLEM = "minimize −x − y subject to x + y ≤ 1, x ≥ 0, y ≥ 0"
QP_PROBLEM = "minimize ½(x² + y²) subject to x + y = 1"


def describe(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {exc}"


def lp_check() -> SolverCheck:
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


def qp_check() -> SolverCheck:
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
        error=describe(exc),
    )
