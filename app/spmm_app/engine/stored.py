"""The decision store: 24 weeks that the study's methods can solve without the market history (memo 20 §3).

The study's own classes do the work. A stand-in market holds the stored inputs under the number of
the decision, so ``build_limits``, ``weekly_cov``, the tree and every model run unchanged. Two things
are written again here, because the originals read prices or the whole scenario pool, which the site
does not publish: the cost per unit traded, and the draw of the scenarios. The tests compare both
with the originals.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd

from spmm.config import Config
from spmm.limits import build_limits
from spmm.market import Market, StaticTables
from spmm.methods import METHODS, Engine, Settings, WeekContext
from spmm.models.common import WeekInputs
from spmm.risk import RiskModel
from spmm.scenarios import ScenarioSet
from spmm.signals import Signals
from spmm.universe import IS_ETF, N

from ..ports import DecisionDate, DecisionRequest, PortError, Results, SavedDecision
from .settings import config_of, frozen_settings, settings_of, weighted

PER_WEEK = ("Z", "h", "sig_hat", "sig_next", "adv", "linear_cost", "pool_mean")


def unit_costs(
    cfg: Config, linear: np.ndarray, sig_next: np.ndarray, adv: np.ndarray, nav: float
) -> tuple[np.ndarray, np.ndarray]:
    """``spmm.costs.optimization_costs`` with the stored half-spread plus fee in place of the prices."""
    k = cfg.costs
    multiplier = float(k.cost_multiplier)
    with np.errstate(divide="ignore", invalid="ignore"):
        share = np.where(adv > 0, float(k.allowance_trade_share_of_nav) * nav / adv, np.inf)
    share = np.minimum(np.nan_to_num(share, nan=np.inf), float(k.allowance_cap_adv_share))
    impact = float(k.impact_k) * np.nan_to_num(sig_next) * np.sqrt(share) * multiplier
    short_fee = np.where(IS_ETF, float(k.short_fee_annual) / 52.0, 0.0) * multiplier
    return linear * multiplier + impact, short_fee


class StoredWeek(WeekContext):
    """A week of the study whose market inputs come from the store."""

    def inputs(self, alpha: np.ndarray | None = None, leverage_cap: float | None = None) -> WeekInputs:
        eng, cfg = self.eng, self.eng.cfg
        m, s = eng.market, eng.signals
        c, f = unit_costs(cfg, eng.linear_cost[self.t], m.risk.sig_next[self.t], m.adv[self.t], self.nav)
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

    def sample(
        self, alpha: np.ndarray, n: int, replication: int = 0, mean_matched: bool = True
    ) -> ScenarioSet:
        """The study's draw of this week: the same rows, centred on ``alpha`` with the same operations."""
        if replication != 0 or n not in self.eng.draws:
            raise PortError(f"the decision store holds no draw number {replication} of {n} scenarios")
        week, sigma = (a[self.eng.place[self.j]] for a in self.eng.draws[n])
        R = week - self.eng.pool_mean[self.t] + alpha
        if mean_matched:
            R = R - R.mean(axis=0) + alpha
        # the days of the draws are not in the store; no model reads them
        return ScenarioSet(R=R, sigma=sigma, p=np.full(n, 1.0 / n), days=np.full(n, -1))

    def pool(self, alpha: np.ndarray) -> ScenarioSet:
        raise PortError("the whole pool of scenarios is not in the decision store")


class StoredEngine(Engine):
    """The shared state of a run, from the store."""

    def __init__(self, store: DecisionStore, cfg: Config, settings: Settings, signals: Signals) -> None:
        self.market, self.signals = store.market(cfg), signals
        self.cfg, self.settings = cfg, settings
        self.regimes, self.j0 = store.regimes, store.j0
        self.linear_cost, self.pool_mean = store.by_week["linear_cost"], store.by_week["pool_mean"]
        self.draws, self.place = store.draws, store.place

    def raw_pool(self, j: int):
        raise PortError("the whole pool of scenarios is not in the decision store")

    def week(self, j: int, nav: float, x0: np.ndarray, method_state: dict | None = None) -> StoredWeek:
        state = {} if method_state is None else method_state
        return StoredWeek(self, j, int(self.signals.pos[j]), float(nav), np.asarray(x0, float), state)


class DecisionStore:
    """The stored weeks, read from the results bundle and checked by it."""

    name = "the 24 stored dates"

    def __init__(self, results: Results, selected: dict) -> None:
        self._frozen = frozen_settings(selected)
        self._dates = results.table("lab/dates")
        inputs, sleeves = results.arrays("lab/inputs"), results.arrays("lab/sleeves")
        self._saved = results.arrays("lab/saved")
        js = [int(j) for j in self._dates.j]
        self.place = {j: i for i, j in enumerate(js)}
        self._j = {date: j for date, j in zip(self._dates.date.dt.strftime("%Y-%m-%d"), js, strict=True)}
        # a decision that is not stored has no entry, so asking for it fails at once
        self.by_week = {name: {j: inputs[name][i] for i, j in enumerate(js)} for name in PER_WEEK}
        self.draws = {n: (inputs[f"week_{n}"], inputs[f"sigma_{n}"]) for n in _sizes(inputs)}
        C = {j: _symmetric(inputs["C_upper"][i]) for i, j in enumerate(js)}
        self.regimes = sleeves["regime"].astype(int)
        days = pd.DatetimeIndex(sleeves["date"])
        count = len(days)
        self._signals = Signals(
            dates=days,
            pos=np.arange(count),  # the store numbers the days by decision
            Z=self.by_week["Z"],
            h=self.by_week["h"],
            C=C,
            sig_hat=self.by_week["sig_hat"],
            gamma=sleeves["gamma"],
            kappa=sleeves["kappa"],
            Rg=sleeves["Rg"],
            Kc=sleeves["Kc"],
            IC=sleeves["IC"],
            cost=None,
            Rw=None,
            rf_week=None,
            IC_raw=None,
            n_weeks=None,
            lw_intensity=None,
        )
        cfg = config_of(DecisionRequest(self._first(), METHODS[0]))
        self.fund_nav = float(cfg.fund.nav)
        self.j0 = int(days.searchsorted(pd.Timestamp(cfg.periods.first_ic_week)))
        self._static = StaticTables.load()

    def _first(self) -> str:
        return next(iter(self._j))

    # ------------------------------------------------------------------ what the pages ask
    def dates(self) -> tuple[DecisionDate, ...]:
        return tuple(
            DecisionDate(day, float(r.vix), bool(r.regime), r.kind)
            for day, r in zip(self._j, self._dates.itertuples(), strict=True)
        )

    def saved(self, date: str, method: str) -> SavedDecision:
        i, k = self.place[self.number(date)], _place_of(method)
        s = self._saved
        return SavedDecision(
            date=date,
            method=method,
            nav=float(s["nav"][i, k]),
            start=s["start"][i, k],
            book=s["book"][i, k],
            from_cash=s["from_cash"][i, k],
            allocation=s["allocation"][i] if method == "SP-MS" else None,
        )

    def number(self, date: str) -> int:
        if date not in self._j:
            raise PortError(f"{date} is not one of the {len(self._j)} dates of the decision store")
        return self._j[date]

    # ------------------------------------------------------------------ what the methods need
    def empty_book(self) -> np.ndarray:
        return np.zeros(N)

    def market(self, cfg: Config) -> Market:
        w = self.by_week
        rows = {j: r for j, r in zip(self.place, self._dates.itertuples(), strict=True)}
        rf = np.full(len(self._signals), np.nan)  # an array: the study also reads an (empty) span of it
        rf[list(rows)] = self._dates.rf
        panel = SimpleNamespace(
            rf=rf,
            vix={j: float(r.vix) for j, r in rows.items()},
            dates={j: r.date for j, r in rows.items()},
            r=np.zeros((0, N)),  # no return is stored: the allocation of SP-MS comes already drifted
        )
        risk = RiskModel(sig=None, sig_next=w["sig_next"], sig_hat=w["sig_hat"], e=None, cs=None, r0=None)
        # the last argument closes the study's test period
        return Market(cfg, panel, None, risk, w["adv"], self._static, self._static.per_instrument(cfg), False)

    def engine(self, request: DecisionRequest, nav: float) -> tuple[StoredEngine, int]:
        j = self.number(request.date)
        settings = settings_of(request, self._frozen)
        return StoredEngine(self, config_of(request), settings, weighted(self._signals, request)), j


def _sizes(inputs) -> list[int]:
    return sorted(int(name.split("_")[1]) for name in inputs if name.startswith("week_"))


def _place_of(method: str) -> int:
    if method not in METHODS:
        raise PortError(f"unknown method {method}")
    return METHODS.index(method)


def _symmetric(upper: np.ndarray) -> np.ndarray:
    C = np.eye(N)
    C[np.triu_indices(N, 1)] = upper
    return np.triu(C, 1).T + C
