"""The statistics printed beside a Sharpe ratio (memo 19, test plan)."""

from __future__ import annotations

import math

import numpy as np
import pytest
from scipy import stats as sps

from spmm.metrics import deflated_sharpe, sharpe, sharpe_difference_test
from spmm_app.services import statistics as stat


def series(seed: int, n: int = 364) -> np.ndarray:
    rng = np.random.default_rng(seed)
    e = 0.02 * rng.standard_t(5, n) + 0.001
    return e + 0.2 * np.r_[0.0, e[:-1]]  # fat tails and some serial correlation


@pytest.mark.parametrize("seed", range(8))
@pytest.mark.parametrize("n", [60, 364])
def test_the_error_is_the_one_of_the_study_s_own_test(seed: int, n: int) -> None:
    """e against -e tests the difference 2 SR, so its standard error is twice the one of e."""
    e = series(seed, n)
    ours = stat.sharpe_estimate(e)
    gap, p = sharpe_difference_test(e, -e)
    assert ours.sharpe == pytest.approx(sharpe(e), abs=1e-12)
    assert ours.se == pytest.approx(abs(gap) / sps.norm.ppf(1 - p / 2) / 2, rel=1e-9)


def test_the_hand_case_of_four_weeks() -> None:
    s = stat.sharpe_estimate(np.array([0.01, -0.01, 0.02, 0.00]), lags=0)
    assert s.sharpe == pytest.approx(2.793, abs=1e-3)  # sqrt(52) x 0.005 / 0.012910
    assert stat.rule_of_thumb_se(4, s.sharpe) == pytest.approx(4.32, abs=5e-3)
    assert s.low < 0 < s.high and not s.differs_from_zero


def test_seven_years_give_an_error_of_0_38() -> None:
    assert stat.rule_of_thumb_se(364) == pytest.approx(0.38, abs=3e-3)
    rng = np.random.default_rng(1)
    errors = [stat.sharpe_estimate(rng.normal(0, 0.02, 364)).se for _ in range(200)]
    assert np.mean(errors) == pytest.approx(0.38, abs=0.02)  # one sample alone varies by about 0.03


def test_the_interval_covers_the_truth_about_95_times_in_100() -> None:
    rng, hits = np.random.default_rng(7), 0
    for _ in range(1000):
        s = stat.sharpe_estimate(rng.normal(0.4 / math.sqrt(52) * 0.02, 0.02, 364))
        hits += s.low <= 0.4 <= s.high
    assert 0.92 <= hits / 1000 <= 0.97


@pytest.mark.parametrize(("n", "half", "most"), [(52, 1.645, 2.49), (364, 0.62, 0.94), (26, 2.33, 3.52)])
def test_smallest_detectable_ratio(n: int, half: float, most: float) -> None:
    assert stat.smallest_detectable_sharpe(n, 0.5) == pytest.approx(half, abs=5e-3)  # the threshold itself
    assert stat.smallest_detectable_sharpe(n) == pytest.approx(most, abs=5e-3)


def test_the_detectable_ratio_is_seen_four_times_out_of_five() -> None:
    rng, true = np.random.default_rng(11), stat.smallest_detectable_sharpe(364)
    e = rng.normal(true / math.sqrt(52), 1.0, (4000, 364))
    t = math.sqrt(364) * e.mean(axis=1) / e.std(axis=1, ddof=1)
    assert (t > sps.norm.ppf(0.95)).mean() == pytest.approx(0.8, abs=0.02)


@pytest.mark.parametrize("n", [6, 7, 11, 30, 62, 294, 100_000])
def test_the_t_point_is_that_of_student(n: int) -> None:
    assert stat.t95(n) == pytest.approx(sps.t.ppf(0.975, n - 1), abs=2e-3)


def test_too_few_weeks_give_no_interval() -> None:
    with pytest.raises(ValueError, match="six weeks"):
        stat.t95(5)


@pytest.mark.parametrize("trials", [2, 47, 500])
def test_the_ratio_reached_by_luck_is_the_one_inside_the_deflated_ratio(trials: int) -> None:
    """A ratio equal to the expected best of the trials has a deflated ratio of one half."""
    e, variance = series(3), 0.001
    e = e - e.mean()
    target = stat.best_sharpe_by_luck(trials, variance) / math.sqrt(52)
    e = e + target * e.std(ddof=1)
    assert deflated_sharpe(e, trials, variance) == pytest.approx(0.5, abs=1e-9)


def test_corrections_for_several_comparisons() -> None:
    assert stat.corrected_p(0.01, 21) == pytest.approx(0.21)
    assert stat.corrected_p(0.3, 21) == 1.0
    assert stat.share_with_a_false_alarm(21) == pytest.approx(1 - 0.95**21)


def test_se_behind_a_p_value() -> None:
    assert stat.se_of_difference(1.96 * 0.4, 2 * (1 - sps.norm.cdf(1.96))) == pytest.approx(0.4)
    assert math.isnan(stat.se_of_difference(1.0, 0.0))


def test_a_series_without_a_ratio_is_refused() -> None:
    with pytest.raises(ValueError, match="do not vary"):
        stat.sharpe_estimate(np.zeros(10))
    with pytest.raises(ValueError, match="three weeks"):
        stat.sharpe_estimate(np.array([0.1, 0.2]))
