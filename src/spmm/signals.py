"""Scores, sleeve portfolios, IC and the alpha rule at every decision day (spec 03).

``Signals.build`` walks through the decision days once and stores, for each day j:
scores Z (5 x 30), holdings h (5 x 30), the correlation C_t, the floored volatility,
exposure gamma_k and transfer cost kappa_k, the holding-week returns, the sleeve
returns and the shrunk IC. ``alpha`` and ``mu`` apply the forecast rule.
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass, fields

import numpy as np
import pandas as pd

from spmm import sleeves
from spmm.costs import optimization_costs
from spmm.market import Market
from spmm.paths import PROCESSED, ensure
from spmm.sleeves.common import sleeve_holdings
from spmm.universe import SLEEVES

log = logging.getLogger(__name__)
K = len(SLEEVES)
CACHE_FORMAT = "v2"  # v2: dates stored as datetime64[ns]; ties in grank at 12 decimals


def shrink_ic(raw: np.ndarray, n: int, prior: float) -> np.ndarray:
    """IC_k = max(0, w IC_k^raw + (1 - w) mean_l IC_l^raw) with w = n / (n + prior) (spec 03 §4)."""
    raw = np.asarray(raw, float)
    w = n / (n + prior)
    return np.maximum(0.0, w * raw + (1 - w) * raw.mean())


@dataclass
class Signals:
    dates: pd.DatetimeIndex
    pos: np.ndarray  # (J,) decision-day positions in the panel
    Z: np.ndarray  # (J, 5, 30)
    h: np.ndarray  # (J, 5, 30) sleeve holdings per unit of capital at 10% volatility
    C: np.ndarray  # (J, 30, 30) shrunk correlation
    sig_hat: np.ndarray  # (J, 30) floored weekly volatility
    cost: np.ndarray  # (J, 30) optimization cost per unit traded at the fund NAV
    Rw: np.ndarray  # (J, 30) holding-week excess return (NaN if the week is not complete)
    rf_week: np.ndarray  # (J,) bill return over the holding week
    gamma: np.ndarray  # (J, 5) risk-weighted gross exposure per unit of capital
    kappa: np.ndarray  # (J, 5) transfer cost per unit of capital
    Rg: np.ndarray  # (J, 5) gross sleeve return of the week
    Kc: np.ndarray  # (J, 5) sleeve trading cost of the week
    IC_raw: np.ndarray  # (J, 5) pooled slope known at t_j
    IC: np.ndarray  # (J, 5) shrunk, floored IC known at t_j
    n_weeks: np.ndarray  # (J,) weeks used in the IC
    lw_intensity: np.ndarray  # (J,)

    @property
    def Rex(self) -> np.ndarray:
        """Net sleeve excess return R^ex = R^g - K (spec 03 §3)."""
        return self.Rg - self.Kc

    def __len__(self) -> int:
        return len(self.dates)

    # ---------------------------------------------------------------- forecast rule
    def alpha(self, j: int, theta: float, weights: np.ndarray | None = None) -> np.ndarray:
        """alpha_i = theta sum_k w_k IC_k sig_hat_i Z^k_i (spec 03 §5)."""
        w = np.ones(K) if weights is None else np.asarray(weights, float)
        return theta * np.nan_to_num(self.sig_hat[j]) * ((w * self.IC[j]) @ self.Z[j])

    def mu(self, j: int, theta: float) -> np.ndarray:
        """Weekly mean of each sleeve portfolio implied by its own forecast."""
        a_k = theta * self.IC[j][:, None] * np.nan_to_num(self.sig_hat[j])[None, :] * self.Z[j]
        return np.sum(self.h[j] * a_k, axis=1)

    # ---------------------------------------------------------------- building
    @classmethod
    def build(cls, market: Market) -> Signals:
        cfg = market.cfg
        sl = cfg.sleeves
        cal = market.cal
        risk = market.risk
        T = market.panel.T
        pos = cal.dec_pos.copy()
        J = len(pos)
        carry = sleeves.carry.carry_table(market)
        nav = float(cfg.fund.nav)
        window = int(cfg.cov.window)
        clip = float(sl.score_clip)
        vol = float(sl.vol_target)

        Z = np.zeros((J, K, 30))
        H = np.zeros((J, K, 30))
        C_all = np.zeros((J, 30, 30))
        SH = np.zeros((J, 30))
        COST = np.zeros((J, 30))
        LW = np.zeros(J)
        for j, t in enumerate(pos):
            sh = risk.sig_hat[t]
            SH[j] = sh
            avail = ~np.isnan(sh)
            sann = np.nan_to_num(sh) * np.sqrt(52.0)
            C, LW[j] = risk.correlation(t, window)
            C_all[j] = C
            z = np.zeros((K, 30))
            z[0] = sleeves.beta.score(C, avail, clip, float(sl.beta_tol), int(sl.beta_max_sweeps))
            z[1] = sleeves.trend.score(risk.cs, t, tuple(sl.trend_horizons), float(sl.trend_normaliser), clip)
            z[2] = sleeves.carry.score(carry[t], sann)
            z[3] = sleeves.country.score(risk.cs, t, tuple(sl.country_mom), tuple(sl.country_val))
            z[4] = sleeves.sector.score(risk.cs, t, tuple(sl.sector_windows))
            z[:, ~avail] = 0.0
            Z[j] = z
            for k in range(K):
                H[j, k] = sleeve_holdings(z[k], sann, C, vol)
            COST[j] = optimization_costs(market, t, nav)[0]

        # holding-week returns: from the close of x_j to the close of x_{j+1}
        r = np.nan_to_num(risk.r0)
        logcum = np.vstack([np.zeros(30), np.cumsum(np.log1p(r), axis=0)])  # logcum[d+1] = sum up to d
        rfcum = np.concatenate([[0.0], np.cumsum(np.log1p(market.panel.rf))])
        Rw = np.full((J, 30), np.nan)
        rfw = np.full(J, np.nan)
        exe = cal.exe_pos
        for j in range(J - 1):
            a, b = exe[j], exe[j + 1]
            if a >= 0 and b >= 0 and b < T:
                Rw[j] = np.expm1(logcum[b + 1] - logcum[a + 1])
                rfw[j] = np.expm1(rfcum[b + 1] - rfcum[a + 1])

        omega = SH * np.sqrt(52.0) / float(cfg.limits.sigma_ref)
        gamma = np.sum(omega[:, None, :] * np.abs(H), axis=2)
        kappa = np.sum(COST[:, None, :] * np.abs(H), axis=2)
        Rg = np.einsum("jki,ji->jk", H, np.nan_to_num(Rw))
        Rg[np.isnan(Rw).all(axis=1)] = np.nan
        dH = np.abs(np.diff(H, axis=0, prepend=np.zeros((1, K, 30))))
        Kc = np.einsum("jki,ji->jk", dH, COST)

        IC_raw, IC, nwk = cls._information_coefficients(cal, Z, Rw, SH, cfg)
        return cls(
            cal.decision, pos, Z, H, C_all, SH, COST, Rw, rfw, gamma, kappa, Rg, Kc, IC_raw, IC, nwk, LW
        )

    @staticmethod
    def _information_coefficients(cal, Z, Rw, SH, cfg):
        """Pooled slope of y on Z over weeks j0..J-2, shrunk toward the average (spec 03 §4)."""
        J = len(Z)
        j0 = cal.first_on_or_after(cfg.periods.first_ic_week)
        prior = float(cfg.alpha.ic_prior_weeks)
        with np.errstate(divide="ignore", invalid="ignore"):
            y = np.nan_to_num(Rw / SH)
        num_w = np.einsum("jki,ji->jk", Z, y)  # week j contribution
        den_w = np.einsum("jki,jki->jk", Z, Z)
        num_w[:j0] = 0.0
        den_w[:j0] = 0.0
        num_c = np.cumsum(num_w, axis=0)
        den_c = np.cumsum(den_w, axis=0)
        IC_raw = np.zeros((J, K))
        IC = np.zeros((J, K))
        nwk = np.zeros(J, int)
        for Jx in range(J):
            last = Jx - 2
            if last < j0:
                continue
            n = Jx - 1 - j0
            with np.errstate(divide="ignore", invalid="ignore"):
                raw = np.where(den_c[last] > 0, num_c[last] / den_c[last], 0.0)
            IC_raw[Jx] = raw
            IC[Jx] = shrink_ic(raw, n, prior)
            nwk[Jx] = n
        return IC_raw, IC, nwk

    # ---------------------------------------------------------------- caching
    @staticmethod
    def cache_key(market: Market) -> str:
        cfg = market.cfg.raw
        keep = {
            k: cfg[k]
            for k in ("fund", "vol", "cov", "sleeves", "alpha", "costs", "liquidity", "limits", "periods")
        }
        blob = (
            json.dumps(keep, sort_keys=True, default=str) + str(market.panel.dates[-1].date()) + CACHE_FORMAT
        )
        return hashlib.sha256(blob.encode()).hexdigest()[:12]

    def save(self, path) -> None:
        arrays = {f.name: getattr(self, f.name) for f in fields(self) if f.name != "dates"}
        np.savez_compressed(path, dates=np.asarray(self.dates, dtype="datetime64[ns]"), **arrays)

    @classmethod
    def load(cls, path) -> Signals:
        z = np.load(path)
        kw = {f.name: z[f.name] for f in fields(cls) if f.name != "dates"}
        return cls(dates=pd.DatetimeIndex(z["dates"]), **kw)

    @classmethod
    def load_or_build(cls, market: Market, use_cache: bool = True) -> Signals:
        path = ensure(PROCESSED) / f"signals_{market.panel.dates[-1].date()}_{cls.cache_key(market)}.npz"
        if use_cache and path.exists():
            return cls.load(path)
        log.info("building signals for %d decision days", len(market.cal))
        s = cls.build(market)
        s.save(path)
        return s
