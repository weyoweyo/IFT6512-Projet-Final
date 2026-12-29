"""One weekly backtest engine for all methods (spec 14 §2-3, §6).

At the close of decision day t_j the method sees data up to t_j and returns x*; the
order is the target number of units, filled at the close of the next trading day x_j:

    N*_i = x*_i NAV_t,   Delta_i = N*_i (1 + rho_{i,x}) - N_{i,x}

Daily accounting, with notionals held from the previous close:

    rho_{i,d} = r_{i,d} + rf_d (ETFs, total return),  r_{i,d} (futures)
    PnL_d     = NAV_{d-1} rf_d + sum_i N_{i,d-1} r_{i,d}
    fees_d    = short-ETF fee + roll cost on anchor days + trading cost on execution days
    NAV_d     = NAV_{d-1} + PnL_d - fees_d
    N_{i,d}   = N_{i,d-1} (1 + rho_{i,d})  (+ Delta_i on execution days)
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from spmm.baselines import forced_trade
from spmm.costs import daily_short_fee, realized_cost_parts, roll_cost
from spmm.data.calendar import TEST, VALIDATION
from spmm.data.panel import VaultError
from spmm.methods import Engine
from spmm.models.chance import breach_matrix
from spmm.scenarios import ScenarioSet
from spmm.universe import IS_ETF, N

log = logging.getLogger(__name__)
BREACH_TOL = 1e-7  # usage above 1 + tol is a breach (solver tolerance is 1e-8; spec says 1e-9)


@dataclass
class BacktestState:
    nav: float
    N: np.ndarray
    day: int
    method_state: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        return {"nav": self.nav, "N": self.N.tolist(), "day": self.day, "method_state": self.method_state}

    @classmethod
    def from_json(cls, d: dict) -> BacktestState:
        return cls(float(d["nav"]), np.array(d["N"], float), int(d["day"]), dict(d.get("method_state", {})))


@dataclass
class BacktestResult:
    method: str
    period: str
    params: dict
    daily: pd.DataFrame  # one row per trading day (first row: the starting close)
    contrib: np.ndarray  # (days, 30) N_{d-1} r_d / NAV_{d-1}
    weekly: pd.DataFrame  # one row per traded decision
    books: dict[str, np.ndarray]  # x0, target, executed (fractions of NAV), trade (dollars), each (W, 30)
    state: BacktestState

    def save(self, path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)
        self.daily.to_parquet(path / "daily.parquet")
        self.weekly.to_parquet(path / "weekly.parquet")
        np.savez_compressed(path / "books.npz", contrib=self.contrib, **self.books)
        meta = {
            "method": self.method,
            "period": self.period,
            "params": self.params,
            "state": self.state.to_json(),
        }
        (path / "meta.json").write_text(json.dumps(meta, indent=1, default=str))

    @classmethod
    def load(cls, path: Path) -> BacktestResult:
        meta = json.loads((path / "meta.json").read_text())
        z = np.load(path / "books.npz")
        books = {k: z[k] for k in z.files if k != "contrib"}
        return cls(
            meta["method"],
            meta["period"],
            meta["params"],
            pd.read_parquet(path / "daily.parquet"),
            z["contrib"],
            pd.read_parquet(path / "weekly.parquet"),
            books,
            BacktestState.from_json(meta["state"]),
        )


def accrue(
    nav: float, N: np.ndarray, r: np.ndarray, rf: float, is_etf: np.ndarray
) -> tuple[float, np.ndarray, np.ndarray]:
    """One day of accounting before fees (spec 14 §3).

    PnL = NAV rf + sum_i N_i r_i, with r the excess return of each instrument. An ETF
    notional grows at its total return r + rf, a futures notional at r. Returns
    (PnL, next notionals, growth rates).
    """
    pnl = nav * rf + float(N @ r)
    rho = r + np.where(is_etf, rf, 0.0)
    return pnl, N * (1 + rho), rho


def _end_day(cal, J: np.ndarray, period: str, truncated: bool) -> int:
    nxt = J[-1] + 1
    if period == VALIDATION and not truncated:
        return int(cal.dec_pos[nxt])  # the run stops at the close of the first test decision day
    if nxt >= len(cal) or cal.exe_pos[nxt] < 0:
        raise ValueError("the last traded week is not complete in this panel")
    return int(cal.exe_pos[nxt])


def run(
    eng: Engine,
    method,
    period: str,
    state: BacktestState | None = None,
    max_weeks: int | None = None,
    params: dict | None = None,
    check_ledger=None,
) -> BacktestResult:
    """Run ``method`` over the decisions traded in ``period`` (spec 14 §8).

    ``check_ledger``: optional callable raising if the run has no line in RESEARCH_LOG.md.
    """
    m = eng.market
    cal, panel = m.cal, m.panel
    if period == TEST and not m.allow_test:
        raise VaultError("the test period needs a market loaded with allow_test=True")
    if check_ledger is not None:
        check_ledger()
    J = cal.traded(period)
    truncated = max_weeks is not None and max_weeks < len(J)
    if truncated:
        J = J[:max_weeks]
    if len(J) == 0:
        raise ValueError(f"no traded decision in period {period}")
    if state is None:
        state = BacktestState(nav=float(eng.cfg.fund.nav), N=np.zeros(N), day=int(cal.dec_pos[J[0]]))
    if state.day != cal.dec_pos[J[0]]:
        raise ValueError("the state does not end on the first decision day of the period")
    end = _end_day(cal, J, period, truncated)
    start = state.day
    n_days = end - start + 1
    D = {
        k: np.zeros(n_days)
        for k in (
            "nav",
            "pnl",
            "rf_pnl",
            "pos_pnl",
            "short_fee",
            "roll_cost",
            "trade_spread_fee",
            "trade_impact",
        )
    }
    D["nav"][0] = state.nav
    contrib = np.zeros((n_days, N))
    nav, Nt, day = state.nav, state.N.copy(), start
    method_state = dict(state.method_state)
    rf, R = panel.rf, np.nan_to_num(panel.r)

    def step(d: int, nav: float, Nt: np.ndarray) -> tuple[float, np.ndarray, np.ndarray]:
        i = d - start
        r = R[d]
        pos = Nt * r
        sf = daily_short_fee(m, Nt)
        rc = roll_cost(m, d, Nt)
        pnl, N_next, rho = accrue(nav, Nt, r, rf[d], IS_ETF)
        new_nav = nav + pnl - sf - rc
        D["pnl"][i], D["rf_pnl"][i], D["pos_pnl"][i] = pnl, nav * rf[d], pos.sum()
        D["short_fee"][i], D["roll_cost"][i], D["nav"][i] = sf, rc, new_nav
        contrib[i] = pos / nav
        return new_nav, N_next, rho

    rows, books = [], {k: np.zeros((len(J), N)) for k in ("x0", "target", "executed", "trade")}
    for w, j in enumerate(J):
        t, x = int(cal.dec_pos[j]), int(cal.exe_pos[j])
        while day < t:
            day += 1
            nav, Nt, _ = step(day, nav, Nt)
        # ---- decision at the close of t (data up to t only)
        x0 = Nt / nav
        wk = eng.week(j, nav, x0, method_state)
        inp = wk.inputs()
        usage0 = inp.limits.usage(x0)
        severity = float(np.maximum(usage0 - 1.0, 0.0).max())
        breach = severity > BREACH_TOL
        ft = forced_trade(inp) if breach else None
        out = method.solve(wk)
        target = out.x * nav
        # ---- execution at the close of x
        day += 1
        assert day == x
        nav, Nt, rho = step(day, nav, Nt)
        delta = target * (1 + rho) - Nt
        parts = realized_cost_parts(m, day, delta / nav, nav)
        cost = parts["spread_fee"] + parts["impact"]
        i = day - start
        D["trade_spread_fee"][i], D["trade_impact"][i] = parts["spread_fee"], parts["impact"]
        nav -= cost
        D["nav"][i] = nav
        Nt = Nt + delta
        executed = Nt / nav
        usage_x = inp.limits.usage(executed)
        row = {
            "j": int(j),
            "date": m.date(t),
            "exe_date": m.date(x),
            "regime": int(eng.regimes[j]),
            "nav_t": wk.nav,
            "usage_max0": float(usage0.max()),
            "breach": bool(breach),
            "severity": severity,
            "breach_rows": ",".join(map(str, np.flatnonzero(usage0 > 1 + BREACH_TOL))),
            "forced_turnover": ft.turnover if ft else 0.0,
            "forced_cost": ft.cost if ft else 0.0,
            "turnover": float(np.abs(delta).sum() / nav),
            "cost": cost,
            "leverage": float(usage_x[0]) * inp.limits.leverage_cap,  # sum_i omega_i |x_i|
            "capital": float(usage_x[1]) * (1 - float(eng.cfg.limits.c_min)),  # sum_i m_i |x_i|
            "usage_max_target": float(inp.limits.usage(out.x).max()),
        }
        row.update(_model_consistent_breach(eng, inp, out.x, j))
        row.update({f"m_{k}": v for k, v in out.info.items() if np.isscalar(v)})
        rows.append(row)
        books["x0"][w], books["target"][w], books["executed"][w], books["trade"][w] = (
            x0,
            out.x,
            executed,
            delta,
        )
        if (w + 1) % 52 == 0:
            log.info("%s %s: week %d/%d, NAV %.0f", method.name, period, w + 1, len(J), nav)
    while day < end:
        day += 1
        nav, Nt, _ = step(day, nav, Nt)
    daily = pd.DataFrame(D, index=pd.DatetimeIndex(panel.dates[start : end + 1], name="date"))
    daily["day"] = np.arange(start, end + 1)
    weekly = pd.DataFrame(rows)
    final = BacktestState(nav=nav, N=Nt, day=end, method_state=method_state)
    return BacktestResult(method.name, period, params or {}, daily, contrib, weekly, books, final)


def _model_consistent_breach(eng: Engine, inp, x: np.ndarray, j: int) -> dict:
    """G of spec 11 with the realized week and multiplier (evaluation only, spec 14 §6)."""
    s, m = eng.signals, eng.market
    cal = m.cal
    if j + 1 >= len(cal) or cal.exe_pos[j + 1] < 0 or np.isnan(s.Rw[j]).all():
        return {"cc_breach": np.nan, "sigma_real": np.nan}
    t, xn = int(cal.dec_pos[j]), int(cal.exe_pos[j + 1])
    if xn + 1 >= m.panel.T:
        return {"cc_breach": np.nan, "sigma_real": np.nan}
    s0, s1 = np.nan_to_num(m.risk.sig[t + 1]), np.nan_to_num(m.risk.sig[xn + 1])
    ok = s0 > 0
    sig = min(float(eng.cfg.scenarios.multiplier_cap), float(np.sqrt(np.mean((s1[ok] / s0[ok]) ** 2))))
    one = ScenarioSet(
        R=np.nan_to_num(s.Rw[j])[None, :], sigma=np.array([sig]), p=np.ones(1), days=np.array([-1])
    )
    G = breach_matrix(x, inp, one)
    return {"cc_breach": float(G.max() > 1e-9), "sigma_real": sig}
