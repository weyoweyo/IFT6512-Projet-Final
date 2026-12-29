"""The market state shared by every model: panel, calendar, risk and static tables.

``Market.load`` is the single entry point used by experiments. It applies the vault
(spec 16 §5): without ``allow_test`` nothing after the end of validation is loaded.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from spmm.config import Config, default_config
from spmm.data.calendar import Calendar
from spmm.data.panel import Panel, check_vault, load_panel
from spmm.paths import STATIC
from spmm.risk import RiskModel
from spmm.universe import ETFS, FUTURES, IX, TICKERS, N


@dataclass(frozen=True)
class StaticTables:
    """Hand-written inputs in ``data/static`` (spec 10 §5-6, spec 06)."""

    futures: pd.DataFrame
    etf_costs: pd.DataFrame
    boj: pd.Series

    @classmethod
    def load(cls, static=STATIC) -> StaticTables:
        fut = pd.read_csv(static / "futures.csv").set_index("ticker")
        etf = pd.read_csv(static / "etf_costs.csv").set_index("ticker")
        boj = pd.read_csv(static / "boj_policy_rate.csv", parse_dates=["date"]).set_index("date")["rate_pct"]
        return cls(fut, etf, boj / 100.0)

    def per_instrument(self, cfg: Config) -> dict[str, np.ndarray]:
        """Arrays in instrument order: half-spread (fraction), point value, tick, margins."""
        hs = np.zeros(N)
        point = np.ones(N)
        tick = np.zeros(N)
        m_long = np.zeros(N)
        m_short = np.zeros(N)
        for t in ETFS:
            i = IX[t]
            hs[i] = float(self.etf_costs.loc[t, "half_spread_bp"]) * 1e-4
            m_long[i] = float(cfg.limits.long_etf_margin)
            m_short[i] = float(cfg.limits.short_etf_margin)
        mult = float(cfg.limits.get("futures_margin_multiplier", 1.0))
        for t in FUTURES:
            i = IX[t]
            point[i] = float(self.futures.loc[t, "dollars_per_point"])
            tick[i] = float(self.futures.loc[t, "tick_points"])
            m_long[i] = m_short[i] = float(self.futures.loc[t, "margin_ratio"]) * mult
        return {"half_spread": hs, "point_value": point, "tick": tick, "m_long": m_long, "m_short": m_short}


@dataclass
class Market:
    cfg: Config
    panel: Panel
    cal: Calendar
    risk: RiskModel
    adv: np.ndarray  # (T, 30) 60-day median dollar volume
    static: StaticTables
    inst: dict[str, np.ndarray]
    allow_test: bool

    @classmethod
    def from_panel(cls, panel: Panel, cfg: Config | None = None, allow_test: bool = False) -> Market:
        cfg = cfg or default_config()
        check_vault(panel, cfg, allow_test)
        risk = RiskModel.build(panel.r, cfg)
        dv = pd.DataFrame(np.where(panel.dv > 0, panel.dv, np.nan))
        w = int(cfg.liquidity.adv_window)
        adv = dv.rolling(w, min_periods=max(5, w // 3)).median().ffill().to_numpy()
        static = StaticTables.load()
        return cls(cfg, panel, panel.calendar(cfg), risk, adv, static, static.per_instrument(cfg), allow_test)

    @classmethod
    def load(cls, cfg: Config | None = None, allow_test: bool = False) -> Market:
        cfg = cfg or default_config()
        return cls.from_panel(load_panel(cfg, allow_test=allow_test), cfg, allow_test)

    # ---- convenience views at decision day position t
    def sigma_ann(self, t: int) -> np.ndarray:
        return np.nan_to_num(self.risk.sig_hat[t]) * np.sqrt(52.0)

    def omega(self, t: int) -> np.ndarray:
        """Risk weight omega_i = sigma_ann_i / sigma_ref (spec 10 §1)."""
        return self.sigma_ann(t) / float(self.cfg.limits.sigma_ref)

    def regime(self, t: int) -> int:
        """1 if VIX at the close of t is at least the stress threshold, else 0."""
        return int(self.panel.vix[t] >= float(self.cfg.regime.vix_stress))

    def date(self, t: int) -> pd.Timestamp:
        return self.panel.dates[t]

    @property
    def tickers(self) -> tuple[str, ...]:
        return TICKERS
