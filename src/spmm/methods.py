"""The seven methods of the comparison behind one interface (spec 14 §1, §8).

Every method receives a :class:`WeekContext` (data up to the decision day only) and
returns a target book x* in fractions of NAV. All methods share the panel, risk
estimates, scores, IC, alpha (theta = 0.5), limits, caps and costs; scenario methods
share the weekly pool and the same draws (seed: date, "weekly-sample", 0).

Implementation choices (recorded in progress.md):
* SP-MS re-centres the same draws on its own alpha and solves with its own leverage
  cap; usage and breaches are recorded under the fund limits for every method.
* The SP-MS allocation drifts between decision days with the sleeve returns from
  t_{j-1} to t_j, which are known at t_j (no look-ahead).
* B2 uses the mean of that week's sample, (r-bar, sigma-bar) = sum_s p_s (r_s, sigma_s).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np

from spmm.baselines import b1
from spmm.costs import optimization_costs
from spmm.limits import build_limits
from spmm.market import Market
from spmm.models import chance, meanvar, twostage
from spmm.models import multistage as ms
from spmm.models import tree as tr
from spmm.models.common import WeekInputs
from spmm.scenarios import RawPool, ScenarioSet, raw_pool, sample, weighted_var
from spmm.seeds import rng
from spmm.signals import Signals


@dataclass(frozen=True)
class Settings:
    """Settings of every method; defaults from config.yaml, selected values from results/selected.json."""

    b: float
    tau: float
    n: int  # sample size of SP, SP-CVaR, SP-MS, B2
    n_chance: int  # sample size of CC
    eps: float
    cc_form: str  # "A" or "B"
    lam: float  # SP-CVaR and SP-MS
    lam_mv: float
    H: int
    theta: float
    beta: float
    lam_ms: float
    tree_no: int = 1
    cap_from_tree: bool = True  # D15 leverage cap on (False: weights only)

    @classmethod
    def defaults(cls, cfg) -> Settings:
        return cls(
            b=float(cfg.scenarios.b_default),
            tau=float(cfg.scenarios.tau_default),
            n=int(cfg.saa.n_default),
            n_chance=int(cfg.saa.n_chance),
            eps=float(cfg.risk.epsilon_default),
            cc_form="A",
            lam=float(cfg.risk.lambda_default),
            lam_mv=float(cfg.risk.lambda_mv_default),
            H=int(cfg.multistage.horizon),
            theta=float(cfg.alpha.theta),
            beta=float(cfg.risk.beta),
            lam_ms=float(cfg.multistage.lambda_ms),
        )

    def with_(self, **kw) -> Settings:
        return replace(self, **kw)


class Engine:
    """Shared state of a run: market, signals, settings and regimes."""

    def __init__(self, market: Market, signals: Signals, settings: Settings | None = None) -> None:
        self.market, self.signals = market, signals
        self.cfg = market.cfg
        self.settings = settings or Settings.defaults(self.cfg)
        self.regimes = np.array([market.regime(p) for p in signals.pos])
        self.j0 = market.cal.first_on_or_after(self.cfg.periods.first_ic_week)
        self._pools: dict[int, RawPool] = {}

    def raw_pool(self, j: int) -> RawPool:
        if j not in self._pools:
            if len(self._pools) > 8:
                self._pools.clear()
            self._pools[j] = raw_pool(self.market, int(self.signals.pos[j]))
        return self._pools[j]

    def week(self, j: int, nav: float, x0: np.ndarray, method_state: dict | None = None) -> WeekContext:
        return WeekContext(
            self,
            j,
            int(self.signals.pos[j]),
            float(nav),
            np.asarray(x0, float),
            method_state if method_state is not None else {},
        )


@dataclass
class WeekContext:
    eng: Engine
    j: int
    t: int
    nav: float
    x0: np.ndarray
    state: dict = field(default_factory=dict)

    @property
    def date(self):
        return self.eng.market.date(self.t)

    @property
    def settings(self) -> Settings:
        return self.eng.settings

    def alpha(self, weights: np.ndarray | None = None) -> np.ndarray:
        return self.eng.signals.alpha(self.j, self.settings.theta, weights)

    def inputs(self, alpha: np.ndarray | None = None, leverage_cap: float | None = None) -> WeekInputs:
        m, s, cfg = self.eng.market, self.eng.signals, self.eng.cfg
        c, f = optimization_costs(m, self.t, self.nav)
        return WeekInputs(
            x0=self.x0,
            alpha=self.alpha() if alpha is None else alpha,
            limits=build_limits(m, self.t, self.nav, leverage_cap),
            c=c,
            f=f,
            M=float(cfg.penalties.M),
            M0=float(cfg.penalties.M0),
            Sigma=m.risk.weekly_cov(self.t, s.C[self.j]),
            holdings=s.h[self.j],
            meta={"date": str(self.date.date()), "j": self.j, "nav": self.nav},
        )

    def pool(self, alpha: np.ndarray) -> ScenarioSet:
        st = self.settings
        return self.eng.raw_pool(self.j).pool(alpha, st.b, st.tau)

    def sample(
        self, alpha: np.ndarray, n: int, replication: int = 0, mean_matched: bool = True
    ) -> ScenarioSet:
        g = rng(str(self.date.date()), "weekly-sample", replication, n, base=int(self.eng.cfg.seeds.base))
        return sample(self.pool(alpha), n, g, alpha, mean_matched)


@dataclass
class MethodOutput:
    x: np.ndarray
    info: dict = field(default_factory=dict)


def _two_stage_info(sol: twostage.TwoStageSolution, scen: ScenarioSet, beta: float) -> dict:
    return {
        "obj_bp": 1e4 * sol.obj,
        "time": sol.time,
        "eta": sol.eta,
        "var_pred": weighted_var(sol.loss, scen.p, beta),
        "cvar_pred": sol.parts["cvar_bp"] / 1e4,
        "forced_share": sol.forced_share,
        "breach_share": sol.breach_share,
        "slack_today": sol.parts["slack_today"],
        "empty": float(np.abs(sol.x).sum() < 1e-9),
    }


class B1:
    name = "B1"

    def solve(self, wk: WeekContext) -> MethodOutput:
        inp = wk.inputs()
        st = b1(inp, float(wk.eng.cfg.b1.vol_target))
        return MethodOutput(st.x, {"vol_scale": st.vol_scale, "cut": st.cut, "slack_today": 0.0})


class B2:
    name = "B2"

    def solve(self, wk: WeekContext) -> MethodOutput:
        inp = wk.inputs()
        scen = wk.sample(inp.alpha, wk.settings.n)
        sol = twostage.mean_value(inp, scen)
        return MethodOutput(
            sol.x, {"obj_bp": 1e4 * sol.obj, "time": sol.time, "slack_today": sol.parts["slack_today"]}
        )


class B3:
    name = "B3"

    def solve(self, wk: WeekContext) -> MethodOutput:
        inp = wk.inputs()
        sol = meanvar.solve(inp, wk.settings.lam_mv)
        return MethodOutput(
            sol.x, {"obj_bp": 1e4 * sol.obj, "time": sol.time, "ex_ante_vol": sol.ex_ante_vol}
        )


class CC:
    name = "CC"

    def solve(self, wk: WeekContext) -> MethodOutput:
        st, cfg = wk.settings, wk.eng.cfg
        inp = wk.inputs()
        scen = wk.sample(inp.alpha, st.n_chance)
        sol = chance.solve(
            inp,
            scen,
            st.eps,
            st.cc_form,
            time_limit=float(cfg.solver.mip_time_backtest),
            mip_gap=float(cfg.solver.mip_gap),
        )
        return MethodOutput(
            sol.x,
            {
                "obj_bp": 1e4 * sol.obj,
                "time": sol.time,
                "form": sol.form,
                "status": sol.status,
                "mip_gap": sol.gap,
                "given_up": sol.given_up,
                "in_sample_breach": sol.in_sample_breach,
            },
        )


class SP:
    """Two-stage model; lam = 0 is method SP, lam > 0 is SP-CVaR; recourse=False is the static variant."""

    def __init__(self, lam: float | None = None, recourse: bool = True, name: str | None = None) -> None:
        self.lam, self.recourse = lam, recourse
        self.name = name or ("SP" if lam == 0 else "SP-CVaR")

    def solve(self, wk: WeekContext) -> MethodOutput:
        st = wk.settings
        lam = st.lam if self.lam is None else self.lam
        inp = wk.inputs()
        scen = wk.sample(inp.alpha, st.n)
        sol = twostage.solve(inp, scen, lam, st.beta, self.recourse)
        return MethodOutput(sol.x, _two_stage_info(sol, scen, st.beta) | {"lam": lam})


def decision_sleeve_returns(
    signals: Signals, market: Market, j_prev: int, j: int
) -> tuple[np.ndarray, float]:
    """Sleeve excess returns and bill return from t_{j_prev} to t_j (known at t_j)."""
    j_prev, j = int(j_prev), int(j)  # I22: a state reloaded from JSON may hold "660"
    a, b = int(signals.pos[j_prev]), int(signals.pos[j])
    r = np.nan_to_num(market.panel.r[a + 1 : b + 1])
    cum = np.expm1(np.log1p(r).sum(axis=0))
    cash = float(np.expm1(np.log1p(market.panel.rf[a + 1 : b + 1]).sum()))
    return signals.h[j_prev] @ cum, cash


class SPMS:
    """Multistage root decision (spec 13 §7, D15) fed to the two-stage model."""

    name = "SP-MS"

    def tree_inputs(self, wk: WeekContext) -> tuple[tr.ScenarioTree, ms.SleeveData]:
        eng, st, cfg = wk.eng, wk.settings, wk.eng.cfg
        s, m = eng.signals, eng.market
        prev = wk.state.get("ms_w")
        if prev is None:
            w_prev = np.r_[1.0, np.zeros(5)]
        else:
            sr, cr = decision_sleeve_returns(s, m, wk.state["ms_j"], wk.j)
            w_prev = ms.drift(np.asarray(prev), sr, cr)
        hist = ms.history_for(s, eng.regimes, wk.j, eng.j0)
        R0 = float((1 + m.panel.rf[wk.t]) ** 5 - 1)
        tree = tr.build_tree(
            hist,
            int(eng.regimes[wk.j]),
            s.mu(wk.j, st.theta),
            R0,
            st.H,
            wk.date.date(),
            st.tree_no,
            max_redraws=int(cfg.multistage.max_redraws),
            base_seed=int(cfg.seeds.base),
        )
        d = ms.SleeveData(
            gamma=s.gamma[wk.j],
            kappa=s.kappa[wk.j],
            w_prev=w_prev,
            lam=st.lam_ms,
            beta=st.beta,
            L=float(cfg.limits.leverage),
            W0=float(cfg.multistage.w0),
        )
        return tree, d

    def solve(self, wk: WeekContext) -> MethodOutput:
        st, cfg = wk.settings, wk.eng.cfg
        tree, d = self.tree_inputs(wk)
        root = ms.solve_extensive(tree, d)
        weights, Lt = ms.root_mapping(
            root.a, d.gamma, float(cfg.limits.leverage), float(cfg.multistage.min_leverage_cap)
        )
        wk.state["ms_w"] = root.w_root.tolist()
        wk.state["ms_j"] = int(wk.j)  # I22: a JSON-native int, so the saved state reloads as it was
        alpha = wk.alpha(weights)
        inp = wk.inputs(alpha=alpha, leverage_cap=Lt if st.cap_from_tree else None)
        scen = wk.sample(alpha, st.n)
        sol = twostage.solve(inp, scen, st.lam, st.beta)
        info = _two_stage_info(sol, scen, st.beta)
        info.update(
            {
                "lam": st.lam,
                "ms_obj_bp": root.obj,
                "ms_time": root.time,
                "leverage_cap": Lt,
                "ms_cash": root.w_root[0],
                "redraws": tree.meta["redraws"],
            }
        )
        info.update({f"ms_a{k}": v for k, v in enumerate(root.a)})
        return MethodOutput(sol.x, info)


class Zero:
    """x* = 0 every week (identity check of spec 14)."""

    name = "ZERO"

    def solve(self, wk: WeekContext) -> MethodOutput:
        return MethodOutput(np.zeros(30), {"slack_today": 0.0})


def make(name: str, **kw):
    """Method object from its name: B1, B2, B3, CC, SP, SP-CVaR, SP-MS (static variant: SP-static)."""
    table = {"B1": B1, "B2": B2, "B3": B3, "CC": CC, "SP-MS": SPMS, "ZERO": Zero}
    if name == "SP":
        return SP(lam=0.0, **kw)
    if name == "SP-CVaR":
        return SP(lam=None, **kw)
    if name == "SP-static":
        return SP(lam=kw.pop("lam", None), recourse=False, name="SP-static")
    return table[name]()


METHODS = ("B1", "B2", "B3", "CC", "SP", "SP-CVaR", "SP-MS")
