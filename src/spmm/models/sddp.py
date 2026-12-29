"""SDDP on a Markov-regime scenario tree, with cuts per stage and regime (spec 13 §6;
Pereira and Pinto 1991; Shapiro 2011; Loehndorf and Shapiro 2019).

Generic over a problem object that gives, for stage h = 0..H:

* ``outcomes(h, g)`` -> list of (key, probability, next regime) of the outcome set
  that follows a stage-(h-1) node of regime g;
* ``stage(h, key)`` -> :class:`StageLP` (``key`` is None at the root);
* ``H`` and ``root_regime``.

A cut of (stage h, parent regime g) approximates the expected cost-to-go of stage h
seen from a stage-(h-1) node of regime g. At a trial state s-hat:

    theta >= sum_o p_o [V_o + G_o'(s - s-hat)],    G_o = T_o' (duals of the state rows)

Forward pass: K paths sampled with their probabilities. Backward pass: from H to 1,
one cut per visited state. Lower bound: the root problem. Upper bound: the current
policy applied at every node of the tree (exact, no sampling).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import highspy
import numpy as np
import pandas as pd

from spmm.models.build import Model
from spmm.models.solve import SolverError, _highs


@dataclass
class StageLP:
    model: Model  # the stage problem without cuts; theta present unless last stage
    state_rows: np.ndarray  # rows whose bounds move by T @ s_in
    T: np.ndarray  # (len(state_rows), n_in)
    state_cols: np.ndarray  # outgoing state; empty at the last stage
    theta: int | None


@dataclass
class Cut:
    alpha: float
    beta: np.ndarray


class _StageSolver:
    """One HiGHS instance per stage problem; cuts are appended as new rows."""

    def __init__(self, st: StageLP) -> None:
        self.st = st
        self.h = _highs(st.model)
        self.h.setOptionValue("primal_feasibility_tolerance", 1e-9)
        self.h.setOptionValue("dual_feasibility_tolerance", 1e-9)
        self.rl = st.model.rl[st.state_rows].copy()
        self.ru = st.model.ru[st.state_rows].copy()
        self.n_cuts = 0
        self.retries = 0
        self.inf = highspy.kHighsInf

    def add_cuts(self, cuts: list[Cut]) -> None:
        st = self.st
        for c in cuts[self.n_cuts :]:
            idx = np.r_[st.theta, st.state_cols].astype(np.int32)
            val = np.r_[1.0, -c.beta]
            self.h.addRow(float(c.alpha), self.inf, len(idx), idx, val)
        self.n_cuts = len(cuts)

    def solve(self, s_in: np.ndarray | None) -> tuple[float, np.ndarray, np.ndarray]:
        st = self.st
        if len(st.state_rows):
            shift = st.T @ s_in
            lo = np.where(np.isfinite(self.rl), self.rl + shift, -self.inf)
            hi = np.where(np.isfinite(self.ru), self.ru + shift, self.inf)
            self.h.changeRowsBounds(len(st.state_rows), st.state_rows.astype(np.int32), lo, hi)
        self.h.run()
        if self.h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
            # numerical trouble after many cuts: retry from a cold start, then with default tolerances
            self.h.clearSolver()
            self.h.run()
        if self.h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
            self.h.setOptionValue("primal_feasibility_tolerance", 1e-7)
            self.h.setOptionValue("dual_feasibility_tolerance", 1e-7)
            self.h.clearSolver()
            self.h.run()
            self.retries += 1
        if self.h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
            raise SolverError(f"stage LP: {self.h.modelStatusToString(self.h.getModelStatus())}")
        sol = self.h.getSolution()
        x = np.array(sol.col_value)
        y = np.array(sol.row_dual)[st.state_rows] if len(st.state_rows) else np.zeros(0)
        obj = float(self.h.getInfo().objective_function_value)
        return obj, x, y


@dataclass
class SDDPResult:
    lower: float
    upper: float
    iterations: int
    time: float
    converged: bool
    root_x: np.ndarray
    stat_stop_iter: int | None  # first iteration at which the statistical test would stop
    history: pd.DataFrame = field(repr=False)


class SDDP:
    def __init__(self, problem, paths_per_iter: int = 8, rng: np.random.Generator | None = None) -> None:
        self.pb = problem
        self.K = paths_per_iter
        self.rng = rng if rng is not None else np.random.default_rng(0)
        self.cuts: dict[tuple[int, int], list[Cut]] = {}
        self.solvers: dict[tuple[int, object], _StageSolver] = {}
        self.regime_of: dict[tuple[int, object], int] = {(0, None): problem.root_regime}

    # ---- stage solves with the right cuts
    def _solver(self, h: int, key) -> _StageSolver:
        if (h, key) not in self.solvers:
            self.solvers[(h, key)] = _StageSolver(self.pb.stage(h, key))
        return self.solvers[(h, key)]

    def solve_stage(self, h: int, key, regime: int, s_in) -> tuple[float, float, np.ndarray, np.ndarray]:
        """(objective, stage cost without theta, outgoing state, state-row duals)."""
        sv = self._solver(h, key)
        if sv.st.theta is not None:
            sv.add_cuts(self.cuts.setdefault((h + 1, regime), []))
        obj, x, y = sv.solve(s_in)
        stage_cost = obj - (x[sv.st.theta] if sv.st.theta is not None else 0.0)
        return obj, stage_cost, x[sv.st.state_cols], y

    def _outcomes(self, h: int, g: int):
        return self.pb.outcomes(h, g)

    def cut_at(self, h: int, g: int, s_hat: np.ndarray) -> Cut:
        alpha, beta = 0.0, np.zeros(len(s_hat))
        for key, p, g2 in self._outcomes(h, g):
            V, _, _, y = self.solve_stage(h, key, g2, s_hat)
            G = self._solver(h, key).st.T.T @ y
            alpha += p * (V - G @ s_hat)
            beta += p * G
        return Cut(alpha, beta)

    # ---- passes
    def forward(self) -> tuple[list[list[tuple[int, np.ndarray]]], np.ndarray]:
        """K sampled paths: list of (regime, state) per stage, and the path costs."""
        H = self.pb.H
        g0 = self.pb.root_regime
        _, c0, s0, _ = self.solve_stage(0, None, g0, None)
        paths, costs = [], np.zeros(self.K)
        for i in range(self.K):
            g, s, total, visited = g0, s0, c0, [(g0, s0)]
            for h in range(1, H + 1):
                outs = self._outcomes(h, g)
                probs = np.array([o[1] for o in outs])
                key, _, g2 = outs[self.rng.choice(len(outs), p=probs / probs.sum())]
                _, c, s, _ = self.solve_stage(h, key, g2, s)
                total += c
                g = g2
                visited.append((g, s))
            paths.append(visited)
            costs[i] = total
        return paths, costs

    def backward(self, paths) -> None:
        for h in range(self.pb.H, 0, -1):
            for visited in paths:
                g, s = visited[h - 1]
                self.cuts.setdefault((h, g), []).append(self.cut_at(h, g, s))

    def lower_bound(self) -> tuple[float, np.ndarray]:
        sv = self._solver(0, None)
        sv.add_cuts(self.cuts.setdefault((1, self.pb.root_regime), []))
        obj, x, _ = sv.solve(None)
        return obj, x

    def exact_policy_cost(self) -> float:
        """Apply the current policy at every node and sum p_node * stage cost."""
        g0 = self.pb.root_regime
        _, c0, s0, _ = self.solve_stage(0, None, g0, None)
        total = c0
        frontier = [(1.0, g0, s0)]
        for h in range(1, self.pb.H + 1):
            nxt = []
            for p, g, s in frontier:
                for key, q, g2 in self._outcomes(h, g):
                    _, c, s2, _ = self.solve_stage(h, key, g2, s)
                    total += p * q * c
                    nxt.append((p * q, g2, s2))
            frontier = nxt
        return total

    def run(
        self,
        max_iter: int = 300,
        stop_gap: float = 0.01,
        ub_every: int = 1,
        z: float = 1.959964,
        v_star: float | None = None,
    ) -> SDDPResult:
        t0 = time.perf_counter()
        rows, stat_iter = [], None
        lb, ub = -np.inf, np.inf
        converged = False
        it = 0
        for it in range(1, max_iter + 1):
            paths, costs = self.forward()
            self.backward(paths)
            lb, _ = self.lower_bound()
            if it % ub_every == 0 or it == max_iter:
                ub = self.exact_policy_cost()
            zbar, sd = float(costs.mean()), float(costs.std(ddof=1)) if self.K > 1 else 0.0
            stat = lb >= zbar - z * sd / np.sqrt(self.K)
            if stat and stat_iter is None:
                stat_iter = it
            rows.append(
                {
                    "iter": it,
                    "lower": lb,
                    "upper": ub,
                    "sample_mean": zbar,
                    "sample_halfwidth": z * sd / np.sqrt(self.K),
                    "stat_stop": stat,
                    "time": time.perf_counter() - t0,
                }
            )
            if ub - lb <= stop_gap:
                converged = True
                break
        _, x = self.lower_bound()
        return SDDPResult(
            lower=lb,
            upper=ub,
            iterations=it,
            time=time.perf_counter() - t0,
            converged=converged,
            root_x=x,
            stat_stop_iter=stat_iter,
            history=pd.DataFrame(rows),
        )
