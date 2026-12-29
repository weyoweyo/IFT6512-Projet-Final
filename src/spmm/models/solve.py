"""Solver wrappers: HiGHS for LPs and MILPs, Clarabel for QPs (spec 16 §2).

The wrappers return a :class:`Result` and raise :class:`SolverError` on any status
other than optimal (a MILP stopped by its time limit with a feasible point is
returned with ``status = "time_limit"``).
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import clarabel
import highspy
import numpy as np
import scipy.sparse as sp

from spmm.models.build import Model


class SolverError(RuntimeError):
    pass


@dataclass
class Result:
    status: str
    obj: float
    x: np.ndarray
    row_dual: np.ndarray | None
    time: float
    mip_gap: float = 0.0


def _highs(model: Model, threads: int = 1) -> highspy.Highs:
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("threads", threads)
    lp = highspy.HighsLp()
    m, n = model.A.shape
    lp.num_col_, lp.num_row_ = n, m
    lp.col_cost_ = model.c
    lp.col_lower_ = np.where(np.isfinite(model.cl), model.cl, -highspy.kHighsInf)
    lp.col_upper_ = np.where(np.isfinite(model.cu), model.cu, highspy.kHighsInf)
    lp.row_lower_ = np.where(np.isfinite(model.rl), model.rl, -highspy.kHighsInf)
    lp.row_upper_ = np.where(np.isfinite(model.ru), model.ru, highspy.kHighsInf)
    lp.offset_ = float(model.offset)
    A = model.A.tocsc()
    lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_ = A.indptr
    lp.a_matrix_.index_ = A.indices
    lp.a_matrix_.value_ = A.data
    if model.integer.any():
        lp.integrality_ = [
            highspy.HighsVarType.kInteger if b else highspy.HighsVarType.kContinuous for b in model.integer
        ]
    h.passModel(lp)
    return h


def solve_lp(
    model: Model,
    *,
    ipm: bool = False,
    tol: float = 1e-8,
    time_limit: float | None = None,
    mip_gap: float | None = None,
    start: np.ndarray | None = None,
    threads: int = 1,
) -> Result:
    """Solve a Model with HiGHS: dual simplex, or interior point with crossover if ``ipm``."""
    h = _highs(model, threads)
    h.setOptionValue("primal_feasibility_tolerance", tol)
    h.setOptionValue("dual_feasibility_tolerance", tol)
    is_mip = bool(model.integer.any())
    if is_mip:
        if mip_gap is not None:
            h.setOptionValue("mip_rel_gap", mip_gap)
        if start is not None:
            sol = highspy.HighsSolution()
            sol.col_value = list(np.asarray(start, float))
            sol.value_valid = True
            h.setSolution(sol)
    elif ipm:
        # crossover stays on: without it the 2013-01-02 pool LP ended 8.6 bp above the optimum
        h.setOptionValue("solver", "ipm")
        h.setOptionValue("run_crossover", "on")
    else:
        h.setOptionValue("solver", "simplex")
        h.setOptionValue("simplex_strategy", 1)  # dual simplex
    if time_limit is not None:
        h.setOptionValue("time_limit", float(time_limit))
    t0 = time.perf_counter()
    h.run()
    elapsed = time.perf_counter() - t0
    st = h.getModelStatus()
    info = h.getInfo()
    sol = h.getSolution()
    name = h.modelStatusToString(st)
    if st == highspy.HighsModelStatus.kOptimal:
        status = "optimal"
    elif st == highspy.HighsModelStatus.kTimeLimit and is_mip and info.primal_solution_status == 2:
        status = "time_limit"
    else:
        raise SolverError(f"HiGHS status: {name}")
    x = np.array(sol.col_value)
    duals = None if is_mip else np.array(sol.row_dual)
    gap = float(info.mip_gap) if is_mip else 0.0
    return Result(status, float(info.objective_function_value), x, duals, elapsed, gap)


def solve_qp(
    P: sp.spmatrix,
    q: np.ndarray,
    A_eq: sp.spmatrix | None,
    b_eq: np.ndarray | None,
    A_ub: sp.spmatrix | None,
    b_ub: np.ndarray | None,
    lb: np.ndarray,
    ub: np.ndarray,
    tol: float = 1e-8,
    threads: int = 1,
) -> Result:
    """min 1/2 x'Px + q'x s.t. A_eq x = b_eq, A_ub x <= b_ub, lb <= x <= ub (Clarabel)."""
    n = len(q)
    blocks, rhs, cones = [], [], []
    if A_eq is not None and A_eq.shape[0]:
        blocks.append(sp.csc_matrix(A_eq))
        rhs.append(np.asarray(b_eq, float))
        cones.append(clarabel.ZeroConeT(A_eq.shape[0]))
    ineq_blocks, ineq_rhs = [], []
    if A_ub is not None and A_ub.shape[0]:
        ineq_blocks.append(sp.csc_matrix(A_ub))
        ineq_rhs.append(np.asarray(b_ub, float))
    fl, fu = np.isfinite(lb), np.isfinite(ub)
    if fl.any():
        ineq_blocks.append(-sp.eye(n, format="csc")[np.flatnonzero(fl)])
        ineq_rhs.append(-lb[fl])
    if fu.any():
        ineq_blocks.append(sp.eye(n, format="csc")[np.flatnonzero(fu)])
        ineq_rhs.append(ub[fu])
    if ineq_blocks:
        Aub = sp.vstack(ineq_blocks, format="csc")
        blocks.append(Aub)
        rhs.append(np.concatenate(ineq_rhs))
        cones.append(clarabel.NonnegativeConeT(Aub.shape[0]))
    A = sp.vstack(blocks, format="csc")
    b = np.concatenate(rhs)
    settings = clarabel.DefaultSettings()
    settings.verbose = False
    settings.max_threads = threads
    settings.tol_gap_abs = tol
    settings.tol_gap_rel = tol
    settings.tol_feas = tol
    Pu = sp.triu(sp.csc_matrix(P), format="csc")
    t0 = time.perf_counter()
    solver = clarabel.DefaultSolver(Pu, np.asarray(q, float), A, b, cones, settings)
    sol = solver.solve()
    elapsed = time.perf_counter() - t0
    if sol.status not in (clarabel.SolverStatus.Solved, clarabel.SolverStatus.AlmostSolved):
        raise SolverError(f"Clarabel status: {sol.status}")
    return Result("optimal", float(sol.obj_val), np.array(sol.x), None, elapsed)


def solve_model_qp(model: Model, P: sp.spmatrix, tol: float = 1e-8) -> Result:
    """Solve a Model with an added quadratic term 1/2 x'Px using Clarabel."""
    return QPForm(model, tol).solve(P, model.c)


class QPForm:
    """The constraints of a Model in Clarabel's conic form, built once.

    Progressive hedging solves the same feasible set hundreds of times with a new
    linear term and penalty; only P and q change between calls.
    """

    def __init__(self, model: Model, tol: float = 1e-8, threads: int = 1) -> None:
        A = model.A.tocsr()
        n = model.A.shape[1]
        eq = np.isfinite(model.rl) & np.isfinite(model.ru) & (model.rl == model.ru)
        up = ~eq & np.isfinite(model.ru)
        lo = ~eq & np.isfinite(model.rl)
        fl, fu = np.isfinite(model.cl), np.isfinite(model.cu)
        I = sp.eye(n, format="csr")
        ineq = sp.vstack([A[up], -A[lo], -I[np.flatnonzero(fl)], I[np.flatnonzero(fu)]], format="csc")
        self.A = sp.vstack([A[eq], ineq], format="csc")
        self.b = np.concatenate([model.rl[eq], model.ru[up], -model.rl[lo], -model.cl[fl], model.cu[fu]])
        self.cones = [clarabel.ZeroConeT(int(eq.sum())), clarabel.NonnegativeConeT(ineq.shape[0])]
        self.offset = float(model.offset)
        self.n = n
        s = clarabel.DefaultSettings()
        s.verbose = False
        s.max_threads = threads
        s.tol_gap_abs = s.tol_gap_rel = s.tol_feas = tol
        s.presolve_enable = False  # keeps the data updatable between solves
        self.settings = s
        self._solver = None

    @staticmethod
    def _finish(sol, elapsed: float, offset: float) -> Result:
        if sol.status not in (clarabel.SolverStatus.Solved, clarabel.SolverStatus.AlmostSolved):
            raise SolverError(f"Clarabel status: {sol.status}")
        return Result("optimal", float(sol.obj_val) + offset, np.array(sol.x), None, elapsed)

    def solve(self, P: sp.spmatrix, q: np.ndarray) -> Result:
        """Build a new solver (any sparsity pattern of P) and solve."""
        Pu = sp.triu(sp.csc_matrix(P), format="csc")
        t0 = time.perf_counter()
        self._solver = clarabel.DefaultSolver(
            Pu, np.asarray(q, float), self.A, self.b, self.cones, self.settings
        )
        sol = self._solver.solve()
        return self._finish(sol, time.perf_counter() - t0, self.offset)

    def resolve(self, P_data: np.ndarray, q: np.ndarray) -> Result:
        """Solve again with new values of P (same sparsity pattern as the last ``solve``) and q."""
        if self._solver is None:
            raise RuntimeError("call solve() once before resolve()")
        t0 = time.perf_counter()
        self._solver.update(P=np.asarray(P_data, float), q=np.asarray(q, float))
        sol = self._solver.solve()
        return self._finish(sol, time.perf_counter() - t0, self.offset)
