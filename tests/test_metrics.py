"""Specs 14 and 15: performance measures, the selection score and intervals."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from spmm.metrics import (
    interval,
    max_drawdown,
    score,
    score_from,
    select,
    sharpe,
    sharpe_difference_test,
    tick_loss,
)


def test_drawdown_golden():
    mdd, dur = max_drawdown(np.array([100, 110, 99, 104, 112.0]))
    assert mdd == pytest.approx(0.10)
    assert dur == 3


def test_drawdown_without_recovery():
    mdd, dur = max_drawdown(np.array([100, 120, 90, 100.0]))
    assert mdd == pytest.approx(0.25) and dur == 2


def test_score_goldens():
    assert score_from(0.0010, 0.02) == pytest.approx(0.05)
    assert score_from(-0.0010, 0.02) == pytest.approx(-0.00002)
    assert score_from(-0.0010, 0.04) < score_from(-0.0010, 0.02)  # more tail risk is worse
    assert score_from(-0.0005, 0.02) > score_from(-0.0010, 0.02)
    assert min(score_from(m, c) for m in (0.0, 1e-6, 0.01) for c in (0.001, 0.5)) >= 0
    assert max(score_from(m, c) for m in (-1e-6, -0.01) for c in (0.001, 0.5)) < 0
    assert score_from(0.0, 0.0) == 0.0


def test_score_of_a_series():
    e = np.array([0.01, -0.02, 0.005, 0.0, 0.015] * 20)
    S, m, C = score(e)
    assert m == pytest.approx(e.mean())
    assert C == pytest.approx(0.02)  # the worst 5% of 100 weeks are the 20 losses of 2%
    assert S == pytest.approx(m / C)


def test_interval_golden():
    m, sd, hw = interval(np.arange(1, 21))
    assert (
        m == pytest.approx(10.5)
        and sd == pytest.approx(5.916, abs=5e-4)
        and hw == pytest.approx(2.769, abs=5e-4)
    )


def test_selection_rule():
    c = pd.DataFrame({"lam": [0.0, 0.05, 0.1, 0.2], "S": [0.10, 0.10, 0.08, 0.2], "sd": [1.0, 1.0, 1.0, 0.1]})
    i, ok = select(c, sd_ref=1.0, share=0.5, tie=1e-6, conservative="lam")
    assert ok and c.loc[i, "lam"] == 0.05  # 0.2 is not admissible; the tie goes to the larger lambda
    j, ok2 = select(c, sd_ref=10.0, share=0.5)
    assert not ok2  # nothing admissible: the largest sd is returned
    k, _ = select(
        c.assign(eps=[0.01, 0.05, 0.1, 0.2]), 1.0, 0.5, conservative="eps", ascending_conservative=True
    )
    assert k == 0


def test_tick_loss():
    pi = np.array([-0.01, 0.02, -0.05, 0.0])
    q = np.full(4, -0.03)
    tl = tick_loss(pi, q, 0.05)
    hits = pi < q
    assert hits.sum() == 1
    assert tl.loss == pytest.approx(np.mean((pi - q) * (0.05 - hits)))


def test_sharpe_ratio_and_difference():
    e = np.array([0.01, -0.005] * 26)
    assert sharpe(e) == pytest.approx(np.sqrt(52) * e.mean() / e.std(ddof=1))
    # Without lags, the test of the difference must agree with a leave-one-out (jackknife) standard error.
    n, g = 356, np.random.default_rng(1)
    common = g.standard_normal(n)
    a = 0.003 + 0.02 * (common + g.standard_normal(n))
    b = 0.001 + 0.01 * (common + g.standard_normal(n))

    def difference(keep: np.ndarray) -> float:
        return a[keep].mean() / a[keep].std() - b[keep].mean() / b[keep].std()

    without_one = np.array([difference(np.arange(n) != i) for i in range(n)])
    se = np.sqrt((n - 1) / n * ((without_one - without_one.mean()) ** 2).sum())
    observed = difference(np.full(n, True))
    gap, p = sharpe_difference_test(a, b, lags=0)
    assert gap == pytest.approx(np.sqrt(52) * observed)
    assert p == pytest.approx(2 * norm.sf(abs(observed) / se), abs=0.005)
