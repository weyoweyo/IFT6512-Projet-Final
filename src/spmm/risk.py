"""Risk estimates (spec 02): EWMA volatility, the sizing floor, shrunk correlation.

Notation: ``sig[d]`` is the EWMA forecast for day d made at the close of d-1
(spec 02 §1); ``sig_next[t]`` is the forecast for t+1 made at t; ``sig_hat[t]`` is
the floored weekly volatility used for sizing at decision day t (spec 02 §3).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from spmm.config import Config


def ewma_variance(r: np.ndarray, phi: float, warmup: int) -> np.ndarray:
    """EWMA variance forecasts, one column per instrument, on each one's own history.

    sig2[d] = phi*sig2[d-1] + (1-phi)*r[d-1]^2; the first value is the variance of the
    first ``warmup`` returns; the first ``warmup`` forecasts are NaN (never used).
    Missing returns after an instrument's first date count as 0.
    """
    T, n = r.shape
    ok = ~np.isnan(r)
    first = np.where(ok.any(0), ok.argmax(0), T)
    rr = np.where(ok, r, 0.0)
    v = np.full((T, n), np.nan)
    started = np.zeros(n, bool)
    cur = np.zeros(n)
    for d in range(T):
        start_now = first == d
        if start_now.any():
            for i in np.flatnonzero(start_now):
                cur[i] = np.var(rr[d : d + warmup, i])
            started |= start_now
        if d > 0:
            upd = started & ~start_now
            cur[upd] = phi * cur[upd] + (1 - phi) * rr[d - 1, upd] ** 2
        v[d, started] = cur[started]
    for i in range(n):
        if first[i] < T:
            v[first[i] : first[i] + warmup, i] = np.nan
    return v


@dataclass
class RiskModel:
    """Daily risk arrays (T x 30) built once from the panel returns."""

    sig: np.ndarray  # forecast for day d, known at d-1
    sig_next: np.ndarray  # forecast for d+1, known at d (unfloored)
    sig_hat: np.ndarray  # floored weekly volatility at d (spec 02 §3)
    e: np.ndarray  # standardized return r_d / sig_d
    cs: np.ndarray  # running sum of e (NaN where e is NaN)
    r0: np.ndarray  # returns with missing values after the first date set to 0

    @classmethod
    def build(cls, r: np.ndarray, cfg: Config) -> RiskModel:
        phi = float(cfg.vol.phi)
        v = ewma_variance(r, phi, int(cfg.vol.warmup_days))
        sig = np.sqrt(v)
        r0 = np.where(np.isnan(r) & ~np.isnan(sig), 0.0, r)
        sig_next = np.sqrt(phi * v + (1 - phi) * np.nan_to_num(r0) ** 2)
        sig_next[np.isnan(v)] = np.nan
        med = pd.DataFrame(sig).expanding(min_periods=int(cfg.vol.floor_min_days)).median().to_numpy()
        floor_med = np.sqrt(5.0) * float(cfg.vol.floor_median_share) * med
        floor_abs = float(cfg.vol.floor_annual) / np.sqrt(52.0)
        raw = np.sqrt(5.0) * sig_next
        sig_hat = np.fmax(raw, np.fmax(np.nan_to_num(floor_med, nan=0.0), floor_abs))
        sig_hat[np.isnan(raw)] = np.nan
        e = r0 / sig
        cs = np.where(np.isnan(e), np.nan, np.cumsum(np.nan_to_num(e), axis=0))
        return cls(sig=sig, sig_next=sig_next, sig_hat=sig_hat, e=e, cs=cs, r0=r0)

    def correlation(self, t: int, window: int) -> tuple[np.ndarray, float]:
        """Shrunk correlation C_t from the last ``window`` standardized returns (spec 02 §4)."""
        lo = max(0, t - window + 1)
        E = np.nan_to_num(self.e[lo : t + 1])
        return ledoit_wolf_correlation(E)

    def weekly_cov(self, t: int, C: np.ndarray) -> np.ndarray:
        """Sigma_t = D C D with D = diag(sig_hat_t)."""
        d = np.nan_to_num(self.sig_hat[t])
        return C * np.outer(d, d)


def ledoit_wolf_correlation(E: np.ndarray) -> tuple[np.ndarray, float]:
    """Ledoit-Wolf (2004) shrinkage toward the scaled identity, rescaled to a correlation.

    Returns (C, intensity) with intensity = b^2/d^2 in [0, 1] (spec 02 §4).
    """
    X = E - E.mean(0)
    T, n = X.shape
    S = X.T @ X / T
    mu = np.trace(S) / n
    d2 = np.sum((S - mu * np.eye(n)) ** 2) / n
    b2_raw = (np.sum(np.sum(X**2, axis=1) ** 2) - T * np.sum(S**2)) / (T * T * n)
    b2 = min(b2_raw, d2)
    k = 0.0 if d2 == 0 else b2 / d2
    sig = k * mu * np.eye(n) + (1 - k) * S
    s = np.sqrt(np.diag(sig))
    s[s == 0] = 1.0
    C = sig / np.outer(s, s)
    np.fill_diagonal(C, 1.0)
    return C, float(k)


def qlike_table(r: np.ndarray, dates: pd.DatetimeIndex, cfg: Config, tickers) -> pd.DataFrame:
    """QLIKE loss mean(ln sig^2 + r^2/sig^2) by phi and instrument (spec 02 §5)."""
    m = (dates >= pd.Timestamp(cfg.vol.phi_check_start)) & (dates <= pd.Timestamp(cfg.vol.phi_check_end))
    out = {}
    for phi in cfg.vol.phi_check_grid:
        v = ewma_variance(r, float(phi), int(cfg.vol.warmup_days))
        rr = np.nan_to_num(r)
        loss = np.log(v[m]) + rr[m] ** 2 / v[m]
        out[f"phi={phi}"] = np.nanmean(loss, axis=0)
    df = pd.DataFrame(out, index=list(tickers))
    df["best"] = df.idxmin(axis=1)
    return df
