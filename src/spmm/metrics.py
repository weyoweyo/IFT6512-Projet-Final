"""Measures of a backtest (spec 14 §7, IR Table 6), the selection score (D17) and intervals.

Weekly net return rho_j = NAV_{x_{j+1}} / NAV_{x_j} - 1 over the complete weeks of the
period (364 in validation, 356 in test); excess e_j = rho_j - compounded bill rate.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

from spmm.backtest import BacktestResult
from spmm.scenarios import weighted_cvar, weighted_var
from spmm.universe import COMMODITY, COUNTRY, INDEX_FUT, IX, RATES_FUT, SECTOR, SLEEVES

GROUPS = {
    "sectors": SECTOR,
    "countries": COUNTRY,
    "commodities": COMMODITY,
    "index futures": INDEX_FUT,
    "treasury futures": RATES_FUT,
}


# ----------------------------------------------------------------------------- basic statistics
def annual_return(r: np.ndarray, periods: int = 52) -> float:
    r = np.asarray(r, float)
    return float(np.prod(1 + r) ** (periods / len(r)) - 1) if len(r) else float("nan")


def sharpe(e: np.ndarray, periods: int = 52) -> float:
    e = np.asarray(e, float)
    sd = e.std(ddof=1)
    return float(np.sqrt(periods) * e.mean() / sd) if sd > 0 else float("nan")


def sortino(e: np.ndarray, periods: int = 52) -> float:
    e = np.asarray(e, float)
    dd = np.sqrt(np.mean(np.minimum(e, 0) ** 2))
    return float(np.sqrt(periods) * e.mean() / dd) if dd > 0 else float("nan")


def volatility(r: np.ndarray, periods: int = 52) -> float:
    return float(np.sqrt(periods) * np.std(r, ddof=1))


def max_drawdown(nav: np.ndarray) -> tuple[float, int]:
    """Largest peak-to-trough fall and the longest stretch (in steps) from a peak to the first
    later value at or above it (to the end if it never recovers)."""
    nav = np.asarray(nav, float)
    peak = np.maximum.accumulate(nav)
    mdd = float(np.max(1 - nav / peak)) if len(nav) else 0.0
    longest, start = 0, 0
    for i in range(1, len(nav)):
        if nav[i] >= peak[i - 1]:
            longest = max(longest, i - start)
            start = i
    longest = max(longest, len(nav) - 1 - start) if len(nav) and nav[-1] < peak[-1] else longest
    return mdd, int(longest)


def cvar(losses: np.ndarray, beta: float = 0.95) -> float:
    losses = np.asarray(losses, float)
    return weighted_cvar(losses, np.full(len(losses), 1 / len(losses)), beta)


def score(e: np.ndarray, beta: float = 0.95) -> tuple[float, float, float]:
    """D17: S = m/C if m >= 0, S = m*C if m < 0, with C = CVaR_0.95 of -e. Returns (S, m, C)."""
    e = np.asarray(e, float)
    m = float(e.mean())
    C = cvar(-e, beta)
    return score_from(m, C), m, C


def score_from(m: float, C: float) -> float:
    """D17 score of a mean excess return m and a tail loss C."""
    if m >= 0:
        return m / C if C > 0 else (0.0 if m == 0 else float("inf"))  # a series that never loses
    return m * C


def select(
    candidates: pd.DataFrame,
    sd_ref: float,
    share: float = 0.5,
    tie: float = 1e-6,
    conservative: str | None = None,
    ascending_conservative: bool = False,
) -> tuple[int, bool]:
    """Index of the admissible candidate with the largest S (spec 15 §1).

    ``candidates`` needs columns S and sd. Ties within ``tie`` go to the more conservative
    candidate (column ``conservative``; larger is more conservative unless
    ``ascending_conservative``). Returns (index, admissible_found).
    """
    ok = candidates[candidates.sd >= share * sd_ref]
    if ok.empty:
        return int(candidates.sd.idxmax()), False
    best = ok.S.max()
    near = ok[ok.S >= best - tie]
    if conservative is not None and len(near) > 1:
        key = near[conservative]
        return int(key.idxmin() if ascending_conservative else key.idxmax()), True
    return int(near.S.idxmax()), True


def interval(values: np.ndarray, level: float = 0.95) -> tuple[float, float, float]:
    """(mean, sd, half-width t sd / sqrt(n)) with the Student quantile."""
    v = np.asarray(values, float)
    n = len(v)
    sd = float(v.std(ddof=1)) if n > 1 else 0.0
    t = float(stats.t.ppf(0.5 + level / 2, n - 1)) if n > 1 else float("nan")
    return float(v.mean()), sd, t * sd / np.sqrt(n) if n > 1 else float("nan")


# ----------------------------------------------------------------------------- from a backtest
def weekly_returns(res: BacktestResult, cal, signals) -> pd.DataFrame:
    """Complete weeks of the period: NAV from execution day to execution day."""
    nav = res.daily.set_index("day")["nav"]
    rows = []
    for j in cal.weeks(res.period):
        a, b = int(cal.exe_pos[j]), int(cal.exe_pos[j + 1])
        if a not in nav.index or b not in nav.index:
            continue
        r = nav[b] / nav[a] - 1
        rf = float(signals.rf_week[j])
        rows.append({"j": int(j), "date": cal.decision[j], "ret": r, "rf": rf, "excess": r - rf})
    out = pd.DataFrame(rows)
    if not out.empty:
        wk = res.weekly.set_index("j")
        out["regime"] = wk.reindex(out.j)["regime"].to_numpy()
    return out


def strategy_contributions(res: BacktestResult, signals) -> dict[str, float]:
    """Per week, project the book on the sleeve portfolios in risk units (spec 14 §7)."""
    tot = dict.fromkeys(list(SLEEVES) + ["unexplained"], 0.0)
    for w, j in enumerate(res.weekly.j.to_numpy()):
        if np.isnan(signals.Rw[j]).all():
            continue
        x = res.books["target"][w]
        Dg = np.nan_to_num(signals.sig_hat[j])
        A = Dg[:, None] * signals.h[j].T
        a, *_ = np.linalg.lstsq(A, Dg * x, rcond=None)
        rg = np.nan_to_num(signals.Rg[j])
        book = float(x @ np.nan_to_num(signals.Rw[j]))
        for k, name in enumerate(SLEEVES):
            tot[name] += a[k] * rg[k]
        tot["unexplained"] += book - float(a @ rg)
    return tot


def asset_contributions(res: BacktestResult) -> dict[str, float]:
    return {g: float(res.contrib[:, [IX[t] for t in names]].sum()) for g, names in GROUPS.items()}


def measures(res: BacktestResult, market, signals, es_index: int = IX["ES=F"]) -> dict:
    """All measures of spec 14 §7 for one run."""
    cal = market.cal
    wr = weekly_returns(res, cal, signals)
    r, e = wr.ret.to_numpy(), wr.excess.to_numpy()
    n = len(r)
    years = n / 52.0
    navw = np.r_[1.0, np.cumprod(1 + r)]
    mdd, dur = max_drawdown(navw)
    S, m, C = score(e)
    d, w = res.daily, res.weekly
    mean_nav = float(d.nav.mean())
    cost_bp = lambda col: 1e4 * float(d[col].sum()) / mean_nav / years if years > 0 else float("nan")
    out = {
        "method": res.method,
        "period": res.period,
        "weeks": n,
        "net_annual_return": annual_return(r),
        "sharpe": sharpe(e),
        "sortino": sortino(e),
        "volatility": volatility(r),
        "sd_excess": float(np.std(e, ddof=1)),
        "max_drawdown": mdd,
        "drawdown_weeks": dur,
        "calmar": annual_return(r) / mdd if mdd > 0 else float("nan"),
        "cvar95": cvar(-r),
        "worst_week": float(r.min()),
        "skewness": float(stats.skew(r)),
        "S": S,
        "mean_excess": m,
        "cvar95_excess": C,
        "turnover": 52.0 * float(w.turnover.mean()),
        "cost_spread_fee_bp": cost_bp("trade_spread_fee"),
        "cost_impact_bp": cost_bp("trade_impact"),
        "cost_short_fee_bp": cost_bp("short_fee"),
        "cost_roll_bp": cost_bp("roll_cost"),
        "leverage_mean": float(w.leverage.mean()),
        "leverage_max": float(w.leverage.max()),
        "capital_mean": float(w.capital.mean()),
        "capital_max": float(w.capital.max()),
        "forced_weeks": int((w.forced_turnover > 0).sum()),
        "forced_turnover_mean": float(w.forced_turnover[w.breach].mean()) if w.breach.any() else 0.0,
        "forced_cost_bp": 1e4 * float(w.forced_cost.sum()),
        "breach_freq": float(w.breach.mean()),
        "breach_sev_mean": float(w.severity[w.breach].mean()) if w.breach.any() else 0.0,
        "breach_sev_max": float(w.severity.max()),
        "cc_breach_rate": float(np.nanmean(w.cc_breach)) if "cc_breach" in w else float("nan"),
        "empty_share": float(np.mean(np.abs(res.books["target"]).sum(axis=1) < 1e-9)),
    }
    if n > 2:
        es = np.array([signals.Rw[j, es_index] for j in wr.j])
        ok = np.isfinite(es)
        slope, _, corr, _, _ = stats.linregress(es[ok], e[ok])
        out["sp500_beta"], out["sp500_corr"] = float(slope), float(corr)
    for name, g in (("calm", 0), ("stress", 1)):
        sub = wr[wr.regime == g]
        out[f"{name}_weeks"] = len(sub)
        if len(sub) > 2:
            out[f"{name}_return"] = annual_return(sub.ret.to_numpy())
            out[f"{name}_sharpe"] = sharpe(sub.excess.to_numpy())
            out[f"{name}_volatility"] = volatility(sub.ret.to_numpy())
            out[f"{name}_cvar95"] = cvar(-sub.ret.to_numpy())
    for yr in (2020, 2022):
        sub = wr[pd.DatetimeIndex(wr.date).year == yr] if n else wr
        if len(sub) > 2:
            out[f"return_{yr}"] = float(np.prod(1 + sub.ret) - 1)
            out[f"mdd_{yr}"] = max_drawdown(np.r_[1.0, np.cumprod(1 + sub.ret.to_numpy())])[0]
    out.update({f"asset_{k}": v for k, v in asset_contributions(res).items()})
    out.update({f"sleeve_{k}": v for k, v in strategy_contributions(res, signals).items()})
    if "m_var_pred" in w and n:
        wk = w.set_index("j")
        var_pred = wk.reindex(wr.j)["m_var_pred"].to_numpy()
        out["cvar_pred_mean"] = float(np.nanmean(wk["m_cvar_pred"]))
        out["var_exceed_share"] = float(np.nanmean(-e > var_pred))
    return out


# ----------------------------------------------------------------------------- tests of difference
def sharpe_difference_test(e1: np.ndarray, e2: np.ndarray, lags: int | None = None) -> tuple[float, float]:
    """Difference of Sharpe ratios with a HAC (Newey-West) delta-method standard error, in the
    spirit of Ledoit and Wolf (2008); their studentized bootstrap is not implemented.
    Returns (difference of annualised Sharpe ratios, two-sided p-value)."""
    e1, e2 = np.asarray(e1, float), np.asarray(e2, float)
    n = len(e1)
    m1, m2 = e1.mean(), e2.mean()
    g1, g2 = (e1**2).mean(), (e2**2).mean()
    sd1, sd2 = np.sqrt(g1 - m1**2), np.sqrt(g2 - m2**2)
    diff = m1 / sd1 - m2 / sd2
    Y = np.column_stack([e1 - m1, e2 - m2, e1**2 - g1, e2**2 - g2])
    L = lags if lags is not None else int(np.floor(4 * (n / 100) ** (2 / 9)))
    Psi = Y.T @ Y / n
    for k in range(1, L + 1):
        G = Y[k:].T @ Y[:-k] / n
        Psi += (1 - k / (L + 1)) * (G + G.T)
    grad = np.array([g1 / sd1**3, -g2 / sd2**3, -m1 / (2 * sd1**3), m2 / (2 * sd2**3)])
    se = float(np.sqrt(grad @ Psi @ grad / n))
    z = diff / se if se > 0 else np.nan
    return float(np.sqrt(52) * diff), float(2 * (1 - stats.norm.cdf(abs(z))))


def deflated_sharpe(e: np.ndarray, n_trials: int, sr_trials_var: float) -> float:
    """Deflated Sharpe ratio (Bailey and Lopez de Prado 2014), per-period Sharpe ratios."""
    e = np.asarray(e, float)
    n = len(e)
    sr = e.mean() / e.std(ddof=1)
    g3, g4 = stats.skew(e), stats.kurtosis(e, fisher=False)
    em = 0.5772156649
    N = max(int(n_trials), 2)
    sr0 = np.sqrt(sr_trials_var) * (
        (1 - em) * stats.norm.ppf(1 - 1 / N) + em * stats.norm.ppf(1 - 1 / (N * np.e))
    )
    den = np.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr**2)
    return float(stats.norm.cdf((sr - sr0) * np.sqrt(n - 1) / den))


@dataclass
class TickLoss:
    loss: float
    hit_rate: float
    se: float


def tick_loss(pi: np.ndarray, q: np.ndarray, level: float) -> TickLoss:
    """mean (pi - q)(level - 1{pi < q}) and the hit rate (spec 09 §7)."""
    hit = pi < q
    l = (pi - q) * (level - hit)
    return TickLoss(float(l.mean()), float(hit.mean()), float(l.std(ddof=1) / np.sqrt(len(l))))


__all__ = [
    "annual_return",
    "sharpe",
    "sortino",
    "volatility",
    "max_drawdown",
    "cvar",
    "score",
    "select",
    "interval",
    "weekly_returns",
    "measures",
    "strategy_contributions",
    "asset_contributions",
    "sharpe_difference_test",
    "deflated_sharpe",
    "tick_loss",
    "weighted_var",
]
