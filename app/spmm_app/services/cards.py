"""The numbers that the method cards and the pages of the study quote, as text.

Results come from the bundle; the fixed parameters from ``content/setup.py``. Nothing is typed by hand.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import fields, is_dataclass, replace

import numpy as np
import pandas as pd

from ..content import setup
from ..content.cards.card import Code
from ..content.language import known
from ..content.methods import METHODS
from ..ports import Results
from . import books, experiments, reliability
from . import results as saved
from .references import References
from .words import displayed, fill, number, percent, plain

FAR = 0.05  # a limit exceeded by more than 5% of its size
AT_LIMIT = 0.999  # share used from which the report counts a limit as reached
COSTS = ("cost_spread_fee_bp", "cost_impact_bp", "cost_roll_bp", "cost_short_fee_bp")
SHORT = {"validation": "v", "test": "t"}


def facts(results: Results, method: str) -> dict[str, str]:
    """Every number that the card of ``method`` may name: its own, the settings and the parameters."""
    out = fixed(results) | _of_the_runs(results, method)
    return out | EXTRA.get(method, lambda _: {})(results)


def everything(results: Results) -> dict[str, str]:
    """The parameters and settings, and the numbers of every method under names such as ``CC.ret_t``."""
    out = fixed(results)
    for m in METHODS:
        out |= {f"{m}.{name}": text for name, text in facts(results, m).items() if name not in out}
    return out


def fixed(results: Results) -> dict[str, str]:
    """Parameters and frozen settings."""
    out = {name: plain(value) for name, (_, value) in setup.PARAMETERS.items()}
    chosen = results.manifest().settings
    out |= {k: plain(chosen[k]) for k in ("n", "lam", "lam_mv", "H", "lam_ms")}
    out |= {
        "eps": percent(chosen["eps"], 0),
        "cc_form": str(chosen["cc_form"]),
        "beta": percent(setup.value("beta"), 0),
    }
    periods = {p: saved.period_facts(results, p) for p in SHORT}
    out |= {f"cash_{SHORT[p]}": percent(f["cash_annual_return"]) for p, f in periods.items()}
    out |= {
        "weeks": plain(periods["validation"]["decisions"]),
        "weeks_t": plain(periods["test"]["decisions"]),
    }
    return out


def _of_the_runs(results: Results, method: str) -> dict[str, str]:
    out = {}
    for period, p in SHORT.items():
        run = saved.final_runs(results, period).loc[method]
        weekly = saved.weekly(results, period, [method])
        costs = float(sum(run[c] for c in COSTS))
        out |= {
            f"ret_{p}": percent(run.net_annual_return),
            f"sharpe_{p}": number(run.sharpe, 2),
            f"vol_{p}": percent(run.volatility),
            f"dd_{p}": percent(run.max_drawdown, 0),
            f"above_{p}": percent(run.breach_freq),
            f"far_{p}": percent(float((weekly.severity > FAR).mean())),
            f"at_limit_{p}": percent(float((weekly.usage_max_target >= AT_LIMIT).mean()), 0),
            f"lev_{p}": number(run.leverage_mean, 1),
            f"costs_{p}": number(costs),
            f"gross_{p}": number(_gross(results, period, method)),
        }
    return out


def _gross(results: Results, period: str, method: str) -> float:
    steps = saved.bridge(results, period, method).set_index("step").value
    return float(steps["gross gain"])


def _b1(results: Results) -> dict[str, str]:
    cut = saved.weekly(results, "validation", ["B1"]).m_cut
    return {"cut_weeks": plain(int((cut > 1).sum())), "cut_mean": number(float(cut.mean()), 1)}


def _correlation(results: Results) -> dict[str, str]:
    return {"corr": number(experiments.value_facts(results)["correlation"], 3)}


def _cc(results: Results) -> dict[str, str]:
    chance = experiments.chance_facts(results)
    years = results.table("years")
    years = years[(years.method == "CC") & (years.period == "test")].set_index("year").ret
    two = [2020, 2025]
    runs = {p: saved.final_runs(results, p).loc["CC"] for p in SHORT}
    count = int(results.facts("methods")["methods"]["CC"]["n_chance"])
    return {
        "n_cc": plain(count),
        "given_up": plain(int(np.floor(count * float(results.manifest().settings["eps"]) + 1e-9))),
        "plain_calm": percent(chance["plain"]["calm"], 0),
        "plain_stress": percent(chance["plain"]["stress"], 0),
        "cc_cost": number(chance["largest_mean_cost_bp"], 1),
        "year_2020": percent(years[2020], 0, sign=True),
        "year_2025": percent(years[2025], 0, sign=True),
        "other_years": percent(1 - float((1 + years.drop(two)).prod()), 0),
        "cc_breach_v": percent(runs["validation"].cc_breach_rate),
        "cc_breach_t": percent(runs["test"].cc_breach_rate),
    }


def _sp(results: Results) -> dict[str, str]:
    v = experiments.value_facts(results)
    return _correlation(results) | {
        "vss_median": "less than 0.001" if v["vss_median"] < 1e-3 else number(v["vss_median"], 3),
        "vss_share": percent(v["vss_share_above"], 0),
        "evpi": number(v["evpi_mean"]),
    }


def _sp_cvar(results: Results) -> dict[str, str]:
    a, v = experiments.aversion_facts(results), experiments.value_facts(results)
    volatility, leverage = a["volatility"], a["leverage_by_year"]
    span = reliability.draw_ranges(results).loc["SP-CVaR"]
    return {
        "lam_vol_0": percent(volatility[0.0], 0),
        "lam_vol_002": percent(volatility[0.02]),
        "lam_vol_005": percent(volatility[0.05]),
        "lev_2013": number(leverage[2013], 1),
        "lev_2019": number(leverage[2019], 1),
        "draw_low": number(span.low, 2),
        "draw_high": number(span.high, 2),
        "vss_lam": number(v["vss_lam_mean"]),
    }


def _sp_ms(results: Results) -> dict[str, str]:
    stages, trees = experiments.stages_facts(results), experiments.tree_facts(results)
    twin = {p: saved.final_runs(results, p).loc["SP-CVaR"].net_annual_return for p in SHORT}
    earned = results.table("exp_draws").pivot(index="draw", columns="method", values="net_annual_return")
    more = int((earned["SP-MS"] > earned["SP-CVaR"]).sum())
    w = saved.weekly(results, "test", ["SP-MS"])
    in_cash = w[[f"m_ms_a{k}" for k in range(5)]].abs().sum(axis=1) < 1e-6
    first = pd.Timestamp(w.date[in_cash].min())
    used = stages["used"]
    return {
        "ret_v_SPCVAR": percent(twin["validation"]),
        "ret_t_SPCVAR": percent(twin["test"]),
        "draws": _word(len(earned)),
        "ms_more": _word(more),
        "ms_less": _word(len(earned) - more),
        "cash_tree_t": percent(books.weeks_all_in_cash(results, "test"), 0),
        "cash_tree_from": f"{first:%B %Y}",
        "other_draws": _word(stages["other_draws"]),
        "mixed_dates": _word(trees["mixed_dates"]),
        "trees": plain(trees["trees"]),
        "tree_leverage": number(trees["largest"], 1),
        "ms_expected": number(used["expected"], 1),
        "ms_lost": number(-used["realized"], 1),
        "ms_costs": number(used["costs"], 1),
    }


def _word(n: int) -> str:
    return (
        ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")[n]
        if n < 10
        else plain(n)
    )


EXTRA: Mapping[str, Callable[[Results], dict[str, str]]] = {
    "B1": _b1,
    "B2": _correlation,
    "CC": _cc,
    "SP": _sp,
    "SP-CVaR": _sp_cvar,
    "SP-MS": _sp_ms,
}


def written(part, values: Mapping[str, str], references: References):
    """The same part of a card with its numbers and its citations written out."""
    if isinstance(part, str):
        return displayed(references.cite(fill(known(part), values)))
    if isinstance(part, tuple):
        return tuple(written(p, values, references) for p in part)
    if isinstance(part, Code):  # the names of a function and of a file are no words
        return replace(part, what=known(part.what))
    if is_dataclass(part):
        return type(part)(
            **{f.name: written(getattr(part, f.name), values, references) for f in fields(part)}
        )
    return part
