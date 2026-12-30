"""Numbers that the pages of the study quote, beside those of the method cards (``cards.py``).

Every one is computed from the bundle. The few that the bundle cannot give are in ``FROM_REPORT``,
each with the words of the report that hold it; a test looks for these words in ``reports/main.tex``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

import numpy as np
import pandas as pd

from ..content.methods import METHODS
from ..ports import Results
from . import experiments, lessons, reliability
from . import results as saved
from . import statistics as stat
from .cards import COSTS, SHORT
from .words import number, percent, plain

CAREFUL = ["B3", "CC", "SP-CVaR", "SP-MS"]  # the methods that look at the risk of next week
FROM_REPORT: Mapping[str, tuple[str, str]] = {
    "pool_first": ("1,372", "it grows from 1,372 scenarios at the start of validation to 3,129 at its end"),
    "pool_last": ("3,129", "it grows from 1,372 scenarios at the start of validation to 3,129 at its end"),
    "farmer": ("−108,390", "finds the optimum $-108{,}390$ and the plan (170, 80, 250)"),
    "farmer_plan": ("170, 80, 250", "finds the optimum $-108{,}390$ and the plan (170, 80, 250)"),
    "choose_runs": ("27", "27 to choose the settings and compare the methods, and later 20 to"),
    "draw_runs": ("20", "27 to choose the settings and compare the methods, and later 20 to"),
    "missed_when": (
        "December 2013 and September 2015",
        r"futures (December 2013 and September 2015): false losses",
    ),
    "missed_day": ("0.5% to 1.2%", r"false losses of 0.5\% to 1.2\% in one day"),
    "missed_cost": ("2.2% to 2.5%", r"which cost B2, SP and CC 2.2\% to 2.5\% of NAV in validation"),
    "doubtful_when": ("28 December 2023", r"price of the 2-year future (28 December 2023)"),
    "doubtful_cost": ("0.4%", r"(28 December 2023) may have cost them 0.4\%"),
    "forced_saving": ("11", r"this saves about 11\bp{} a year at most"),
    "gain_low": ("3%", r"the whole expected gain of a book is 3\% to 6\% of its weekly"),
    "gain_high": ("6%", r"the whole expected gain of a book is 3\% to 6\% of its weekly"),
}


def scenarios(results: Results) -> dict[str, str]:
    """How the past weeks are weighted, and why they are moved to the forecast."""
    kernel = results.table("exp_kernel")
    chosen = kernel[kernel.chosen].iloc[0]
    history = 1e4 * np.abs(results.arrays("lab/inputs")["pool_mean"])
    forecast = 1e4 * np.abs(lessons.forecasts(results))
    return {
        "pairs": plain(len(kernel)),
        "pairs_apart": percent(math.ceil(100 * (kernel.loss.max() / kernel.loss.min() - 1)) / 100, 0),
        "misses": percent(float(chosen.hit_rate)),
        "history_mean": number(float(history.mean())),
        "history_max": number(float(history.max())),
        "forecast_mean": number(float(forecast.mean())),
    } | _from_report("pool_first", "pool_last")


def algorithms(results: Results) -> dict[str, str]:
    """What the comparison of the three algorithms showed."""
    f = experiments.algorithm_facts(results)
    low, high = f["ph_wrong_gap"]
    return {
        "sddp_few": plain(f["sddp_iterations"][0]),
        "sddp_many": plain(f["sddp_iterations"][1]),
        "sddp_early": f"{f['sddp_early_stop'][0]} to {f['sddp_early_stop'][1]}",
        "ph_runs": plain(f["ph_runs"]),
        "ph_converged": plain(f["ph_converged"]),
        "ph_wrong": plain(f["ph_wrong"]),
        "ph_low": number(low),
        "ph_high": number(high),
        "paths_large": plain(f["large_paths"][-1]),
        "ef_large": number(f["large_ef"][-1]),
        "ph_minutes": f"{f['large_ph_minutes'][0]:.0f} to {f['large_ph_minutes'][1]:.0f}",
    } | _from_report("farmer", "farmer_plan")


def selection(results: Results) -> dict[str, str]:
    """How much was tried before the settings were frozen."""
    found = reliability.luck(results)
    return {
        "trials": plain(found["trials"]),
        "logged": plain(found["logged"]),
        "by_luck": number(found["by_luck"], 2),
        "best": number(found["best"], 2),
        "best_method": str(found["best_method"]),
    } | _from_report("choose_runs", "draw_runs")


def weak_data() -> dict[str, str]:
    """What is known to be wrong or uncertain in the data."""
    return _from_report("missed_when", "missed_day", "missed_cost", "doubtful_when", "doubtful_cost")


def honest(results: Results) -> dict[str, str]:
    """The statements to make before any money is at stake."""
    out: dict[str, str] = {}
    for period, p in SHORT.items():
        weeks = saved.period_facts(results, period)["complete_weeks"]
        out |= {
            f"se_{p}": number(stat.rule_of_thumb_se(weeks), 2),
            f"detect_{p}": number(stat.smallest_detectable_sharpe(weeks), 1),
        }
    every = results.table("sharpe")
    above_zero = int((every.low > 0).sum())
    pair = _pair(results, "test", "CC", "B3")
    for period, p in SHORT.items():
        runs = saved.final_runs(results, period)
        calm, rough = runs.breach_freq.loc[CAREFUL], runs.breach_freq.drop(CAREFUL)
        out |= {
            f"calm_{p}": percent(float(calm.max())),
            f"rough_low_{p}": percent(float(rough.min()), 0),
            f"rough_high_{p}": percent(float(rough.max()), 0),
            f"cc_broke_{p}": percent(float(runs.cc_breach_rate["CC"])),
        }
    return (
        out
        | {
            "ratios": plain(len(every)),
            "ratios_above": "None" if above_zero == 0 else plain(above_zero),
            "p_cc_b3": number(pair.p, 2),
            "p_smallest": number(reliability.pairs(results, "test").p_corrected.min(), 2),
            "pairs_of_methods": plain(len(METHODS) * (len(METHODS) - 1) // 2),
            "cost_low": percent(float(min(_costs(results, p).min() for p in SHORT))),
            "cost_high": percent(float(max(_costs(results, p).max() for p in SHORT))),
        }
        | _from_report("forced_saving", "gain_low", "gain_high")
    )


def _costs(results: Results, period: str) -> pd.Series:
    return saved.final_runs(results, period)[list(COSTS)].sum(axis=1) / 1e4


def _pair(results: Results, period: str, a: str, b: str) -> pd.Series:
    rows = results.table("pairs")
    rows = rows[(rows.period == period) & rows["first"].isin([a, b]) & rows["second"].isin([a, b])]
    return rows.iloc[0]


def _from_report(*names: str) -> dict[str, str]:
    return {n: FROM_REPORT[n][0] for n in names}
