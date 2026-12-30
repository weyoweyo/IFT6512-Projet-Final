"""Statistics printed beside a Sharpe ratio (memo 19 §4).

The measures themselves (return, Sharpe ratio, drawdown, CVaR) are the study's own and are read
from its saved results. This module adds only what says how sure such a number is: a standard
error and an interval for one Sharpe ratio, and the correction for several comparisons.

The standard error uses the estimator of the study's own test of a difference
(``spmm.metrics.sharpe_difference_test``), restricted to one series: the delta method on the mean
and the second moment of the weekly excess returns, with a Newey-West covariance. A test compares
the two on random series, so the app and the study never disagree.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import NormalDist  # the standard library, not this module

import numpy as np

WEEKS_PER_YEAR = 52
Z95 = 1.959963984540054  # 97.5% point of the standard normal law


@dataclass(frozen=True)
class SharpeEstimate:
    """One annualised Sharpe ratio and how sure it is."""

    n: int  # weeks
    sharpe: float  # sqrt(52) mean / standard deviation, as the study computes it
    se: float  # standard error, annualised, robust to serial correlation
    low: float  # 95% interval
    high: float
    t: float  # sharpe * sqrt(n / 52): the ratio in units of its rule-of-thumb error
    lags: int  # lags of the Newey-West covariance
    skewness: float
    kurtosis: float  # 3 for a normal law

    @property
    def differs_from_zero(self) -> bool:
        return not (self.low <= 0.0 <= self.high)


def newey_west_lags(n: int) -> int:
    """The rule of the study's test: floor(4 (n / 100)^(2/9))."""
    return int(math.floor(4 * (n / 100) ** (2 / 9)))


def sharpe_estimate(excess: np.ndarray, lags: int | None = None) -> SharpeEstimate:
    """Sharpe ratio of weekly excess returns with its standard error and 95% interval.

    With m the mean and g the second moment, the weekly ratio is m / sqrt(g - m^2). Its gradient
    is (g, -m/2) / sd^3, and the covariance of (e - m, e^2 - g) is estimated with Bartlett weights.
    """
    e = np.asarray(excess, float)
    n = len(e)
    if n < 3:
        raise ValueError("a Sharpe ratio needs at least three weeks")
    m, g = float(e.mean()), float((e**2).mean())
    var = g - m * m
    if var <= 0:
        raise ValueError("the returns do not vary: the Sharpe ratio is not defined")
    sd = math.sqrt(var)
    L = newey_west_lags(n) if lags is None else int(lags)
    Y = np.column_stack([e - m, e**2 - g])
    psi = Y.T @ Y / n
    for k in range(1, L + 1):
        G = Y[k:].T @ Y[:-k] / n
        psi += (1 - k / (L + 1)) * (G + G.T)
    grad = np.array([g / sd**3, -m / (2 * sd**3)])
    se = math.sqrt(WEEKS_PER_YEAR) * math.sqrt(float(grad @ psi @ grad) / n)
    ratio = math.sqrt(WEEKS_PER_YEAR) * m / float(e.std(ddof=1))
    centred = e - m
    return SharpeEstimate(
        n=n,
        sharpe=ratio,
        se=se,
        low=ratio - Z95 * se,
        high=ratio + Z95 * se,
        t=ratio * math.sqrt(n / WEEKS_PER_YEAR),
        lags=L,
        skewness=float((centred**3).mean() / sd**3),
        kurtosis=float((centred**4).mean() / sd**4),
    )


def rule_of_thumb_se(n: int, sharpe: float = 0.0) -> float:
    """Standard error for independent normal returns: sqrt((52 + SR^2 / 2) / (n - 1)).

    For a ratio near zero this is one over the square root of the number of years: 0.38 for seven.
    """
    return math.sqrt((WEEKS_PER_YEAR + sharpe**2 / 2) / (n - 1))


def smallest_detectable_sharpe(n: int, power: float = 0.8) -> float:
    """The true Sharpe ratio that n weeks tell from zero in a share ``power`` of the cases, one-sided at 5%.

    A true ratio equal to the 5% threshold itself would be seen only half of the time.
    """
    q = NormalDist().inv_cdf
    return (q(0.95) + q(power)) * math.sqrt(WEEKS_PER_YEAR / n)


def t95(n: int) -> float:
    """97.5% point of Student's law for the mean of n values: 2.2 for 11 weeks, 1.96 for very many.

    The series of Cornish and Fisher around the normal point; exact to 0.001 from six values on.
    """
    if n < 6:
        raise ValueError("an interval for a mean needs at least six weeks")
    z, v = Z95, n - 1
    terms = (
        (z**3 + z) / 4,
        (5 * z**5 + 16 * z**3 + 3 * z) / 96,
        (3 * z**7 + 19 * z**5 + 17 * z**3 - 15 * z) / 384,
        (79 * z**9 + 776 * z**7 + 1482 * z**5 - 1920 * z**3 - 945 * z) / 92160,
    )
    return z + sum(term / v**k for k, term in enumerate(terms, 1))


def corrected_p(p: float, comparisons: int) -> float:
    """Bonferroni: the p-value times the number of comparisons, at most 1."""
    return min(1.0, comparisons * p)


def share_with_a_false_alarm(comparisons: int, level: float = 0.05) -> float:
    """Chance that at least one of several independent comparisons looks significant by luck."""
    return 1 - (1 - level) ** comparisons


def best_sharpe_by_luck(trials: int, weekly_variance: float) -> float:
    """Annualised Sharpe ratio that the best of ``trials`` settings without skill is expected to reach.

    The expected maximum used by the deflated Sharpe ratio (Bailey and López de Prado, 2014), as in
    ``spmm.metrics.deflated_sharpe``; ``weekly_variance`` is the variance of the weekly ratios tried.
    """
    n, euler = max(int(trials), 2), 0.5772156649
    q = NormalDist().inv_cdf
    weekly = math.sqrt(weekly_variance) * ((1 - euler) * q(1 - 1 / n) + euler * q(1 - 1 / (n * math.e)))
    return math.sqrt(WEEKS_PER_YEAR) * weekly


def se_of_difference(difference: float, p: float) -> float:
    """Standard error behind a two-sided normal test, from its estimate and its p-value."""
    if not 0 < p < 1:
        return float("nan")
    return abs(difference) / NormalDist().inv_cdf(1 - p / 2)
