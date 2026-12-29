"""Filtered historical simulation with kernel weights (spec 09, D7, D8).

At decision-day position t every analogue day d (d >= first full day, d + 6 <= t)
gives one scenario: six daily steps rescaled by today's EWMA volatility, the weekly
return of steps 2-6 and a volatility multiplier, weighted by VIX distance and age,
then re-centred so that the weighted mean is alpha_t.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from spmm.market import Market


@dataclass(frozen=True)
class ScenarioSet:
    """Weekly scenarios (r_s, sigma_s) with probabilities p_s."""

    R: np.ndarray  # (S, 30) weekly excess returns
    sigma: np.ndarray  # (S,) volatility multiplier
    p: np.ndarray  # (S,) probabilities, sum 1
    days: np.ndarray  # (S,) analogue-day positions (for traceability)

    def __len__(self) -> int:
        return len(self.p)

    @property
    def ess(self) -> float:
        return float(1.0 / np.sum(self.p**2))

    def mean(self) -> tuple[np.ndarray, float]:
        """Mean scenario (r-bar, sigma-bar) (spec 09 §4)."""
        return self.p @ self.R, float(self.p @ self.sigma)

    def subset(self, idx: np.ndarray, p: np.ndarray | None = None) -> ScenarioSet:
        q = self.p[idx] if p is None else p
        return ScenarioSet(self.R[idx], self.sigma[idx], q / q.sum(), self.days[idx])


def kernel_weights(chi: np.ndarray, chi_t: float, age: np.ndarray, b: float, tau: float) -> np.ndarray:
    """psi_d proportional to exp(-(chi_d - chi_t)^2 / (2 b^2)) 2^(-age/tau) (IR eq. 2)."""
    logw = np.zeros(len(chi))
    if np.isfinite(b):
        logw -= (chi - chi_t) ** 2 / (2.0 * b * b)
    if np.isfinite(tau):
        logw -= age / tau * np.log(2.0)
    w = np.exp(logw - logw.max())
    return w / w.sum()


def fhs_paths(sig1: np.ndarray, E: np.ndarray, phi: float) -> tuple[np.ndarray, np.ndarray]:
    """Six-step recursion (spec 09 §2).

    sig1 : (30,) today's forecast for tomorrow; E : (S, 6, 30) standardized returns of
    days d+1..d+6. Returns (weekly return of steps 2-6, sigma^(7)) with shapes (S, 30).
    """
    v = np.broadcast_to(sig1**2, E.shape[::2]).copy()  # (S, 30)
    week = np.ones_like(v)
    for j in range(E.shape[1]):
        rj = np.sqrt(v) * E[:, j, :]
        if j >= 1:
            week *= 1.0 + rj
        v = phi * v + (1.0 - phi) * rj**2
    return week - 1.0, np.sqrt(v)


def multiplier(sig7: np.ndarray, sig1: np.ndarray, cap: float) -> np.ndarray:
    """sigma_d = min{cap, sqrt(mean_i (sig7_i / sig1_i)^2)} over instruments with a forecast."""
    ok = sig1 > 0
    ratio = (sig7[:, ok] / sig1[ok]) ** 2
    return np.minimum(cap, np.sqrt(ratio.mean(axis=1)))


@dataclass(frozen=True)
class RawPool:
    """Rescaled analogue weeks at t before weighting and re-centring."""

    week: np.ndarray  # (S, 30) weekly return of steps 2-6
    sigma: np.ndarray  # (S,) volatility multiplier
    days: np.ndarray  # (S,) analogue-day positions
    chi: np.ndarray  # (S,) log VIX of the analogue days
    chi_t: float  # log VIX today
    age: np.ndarray  # (S,) t - d in trading days

    def weights(self, b: float, tau: float) -> np.ndarray:
        return kernel_weights(self.chi, self.chi_t, self.age, b, tau)

    def pool(self, alpha: np.ndarray, b: float, tau: float) -> ScenarioSet:
        psi = self.weights(b, tau)
        R = self.week - psi @ self.week + alpha  # re-centring (D8)
        return ScenarioSet(R=R, sigma=self.sigma, p=psi, days=self.days)


def raw_pool(market: Market, t: int) -> RawPool:
    """Six-step FHS paths from every analogue day d with d + 6 <= t (spec 09 §1-3)."""
    cfg = market.cfg
    steps = int(cfg.scenarios.steps)
    first = int(market.panel.dates.searchsorted(pd.Timestamp(cfg.sample.first_full_day)))
    days = np.arange(first, t - steps + 1)
    if len(days) == 0:
        raise ValueError("no analogue days before this decision day")
    e = np.nan_to_num(market.risk.e)
    E = np.stack([e[days + j] for j in range(1, steps + 1)], axis=1)  # (S, 6, 30)
    sig1 = np.nan_to_num(market.risk.sig_next[t])
    week, sig7 = fhs_paths(sig1, E, float(cfg.vol.phi))
    sigma = multiplier(sig7, sig1, float(cfg.scenarios.multiplier_cap))
    chi = np.log(market.panel.vix)
    return RawPool(week, sigma, days, chi[days], float(chi[t]), (t - days).astype(float))


def build(market: Market, t: int, alpha: np.ndarray, b: float, tau: float) -> ScenarioSet:
    """The full weighted pool P_t at decision-day position t (spec 09 §1-4)."""
    return raw_pool(market, t).pool(alpha, b, tau)


def sample(
    pool: ScenarioSet,
    n: int,
    rng: np.random.Generator,
    alpha: np.ndarray | None = None,
    mean_matched: bool = True,
) -> ScenarioSet:
    """N draws with replacement with probabilities psi, each with probability 1/N (spec 09 §5).

    Mean-matched: r_s <- r_s - mean(r) + alpha.
    """
    idx = rng.choice(len(pool), size=n, replace=True, p=pool.p)
    R = pool.R[idx]
    if mean_matched:
        target = pool.p @ pool.R if alpha is None else alpha
        R = R - R.mean(axis=0) + target
    return ScenarioSet(R=R, sigma=pool.sigma[idx], p=np.full(n, 1.0 / n), days=pool.days[idx])


def with_mean(s: ScenarioSet, mean: np.ndarray) -> ScenarioSet:
    """Shift a scenario set so that its weighted mean equals ``mean``."""
    return replace(s, R=s.R - s.p @ s.R + mean)


# --------------------------------------------------------------------------- risk measures
def weighted_var(losses: np.ndarray, weights: np.ndarray, beta: float) -> float:
    """Smallest loss whose cumulative weight (losses sorted ascending) reaches beta."""
    order = np.argsort(losses, kind="stable")
    cw = np.cumsum(weights[order])
    k = int(np.searchsorted(cw, beta - 1e-12))
    return float(losses[order][min(k, len(losses) - 1)])


def weighted_cvar(losses: np.ndarray, weights: np.ndarray, beta: float) -> float:
    """CVaR_beta = min_eta { eta + E[(l - eta)^+] / (1 - beta) } (Rockafellar-Uryasev)."""
    eta = weighted_var(losses, weights, beta)
    return float(eta + np.sum(weights * np.maximum(losses - eta, 0.0)) / (1.0 - beta))


def weighted_quantile(x: np.ndarray, weights: np.ndarray, q: float) -> float:
    """Lower q-quantile of x under weights (smallest x with cumulative weight >= q)."""
    return weighted_var(x, weights, q)
