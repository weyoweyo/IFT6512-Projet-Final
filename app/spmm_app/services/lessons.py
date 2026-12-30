"""The numbers behind the teaching figures: formulas of the report applied to stored inputs."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..content.setup import LISTS, value
from ..ports import Results
from . import decisions
from . import results as saved

SLEEVES = decisions.SLEEVES
BURN_IN = "burn-in"
FIRST_DAY = pd.Timestamp("2007-05-01")  # first day of the study (sample.start of config.yaml)


# ------------------------------------------------------------------------------ calendar
def periods(results: Results) -> pd.DataFrame:
    """The three periods: name, start, end, decisions."""
    rows = []
    facts = {p: saved.period_facts(results, p) for p in ("validation", "test")}
    first = pd.Timestamp(facts["validation"]["first_decision"])
    burn_in = int(results.table("exp_value").j.iloc[0])  # decisions are counted from the first week on
    rows.append((BURN_IN, FIRST_DAY, first, burn_in))
    for p, f in facts.items():
        end = pd.Timestamp(f["last_day"])
        rows.append((p, pd.Timestamp(f["first_decision"]), end, f["decisions"]))
    return pd.DataFrame(rows, columns=["period", "start", "end", "decisions"])


# ------------------------------------------------------------------------------ forecast
def forecast(results: Results, date: str, ticker: str) -> tuple[pd.DataFrame, dict[str, float]]:
    """eq:alpha for one instrument on a stored date: one row per sleeve, and the volatility and the sum."""
    i, n = _place(results, date), tickers(results).index(ticker)
    inputs = results.arrays("lab/inputs")
    score, sigma = inputs["Z"][i, :, n], float(inputs["sig_hat"][i, n])
    ic = _sleeve_row(results, date, "IC")
    part = 1e4 * value("theta") * sigma * ic * score
    rows = pd.DataFrame({"sleeve": SLEEVES, "score": score, "ic": ic, "part": part})
    return rows, {"sigma": sigma, "alpha_bp": float(part.sum()), "theta": value("theta")}


def forecasts(results: Results) -> np.ndarray:
    """eq:alpha for every instrument on the 24 stored dates (one row per date)."""
    inputs = results.arrays("lab/inputs")
    ic = np.array([_sleeve_row(results, d, "IC") for d in decisions.dates(results).date])
    return value("theta") * inputs["sig_hat"] * np.einsum("dk,dkn->dn", ic, inputs["Z"])


def sampled(results: Results, dates: Sequence[str], names: Sequence[str], n: int = 100) -> pd.DataFrame:
    """The ``n`` scenarios of a date for some instruments, moved to the forecast: row, series, each, value."""
    inputs, alpha, place = results.arrays("lab/inputs"), forecasts(results), tickers(results)
    kinds = decisions.dates(results).set_index("date").kind
    rows = []
    for d in dates:
        i = _place(results, d)
        week = inputs[f"week_{n}"][i]
        week = week - week.mean(axis=0) + alpha[i]  # the mean-matched sample
        for name in names:
            rows += [
                (name, f"{d}, {kinds[d]}", str(s + 1), float(r))
                for s, r in enumerate(week[:, place.index(name)])
            ]
    return pd.DataFrame(rows, columns=["row", "series", "each", "value"])


def tickers(results: Results) -> list[str]:
    return [r["ticker"] for r in results.facts("universe")["instruments"]]


def _place(results: Results, date: str) -> int:
    known = decisions.dates(results).date
    return int(known.index[known == date][0])


def _sleeve_row(results: Results, date: str, name: str) -> np.ndarray:
    sleeves = results.arrays("lab/sleeves")
    at = np.flatnonzero(sleeves["date"].astype("datetime64[D]") == np.datetime64(date))
    return sleeves[name][int(at[0])]


# ------------------------------------------------------------------------------ costs
@dataclass(frozen=True, eq=False)
class CostCurve:
    data: pd.DataFrame  # trade (share of NAV), series, value (bp of the trade)
    constant_bp: float  # the cost per unit that the models use
    cap: float  # largest trade, share of NAV


COST_SERIES = ("cost charged by the backtest", "cost that the models see")


def cost_curve(results: Results, date: str, ticker: str, nav: float) -> CostCurve:
    """Cost per unit traded against the size of the trade, for one instrument on a stored date."""
    i, n = _place(results, date), tickers(results).index(ticker)
    a = results.arrays("lab/inputs")
    linear, sigma, volume = (float(a[k][i, n]) for k in ("linear_cost", "sig_next", "adv"))
    k, share = value("impact"), value("trade_share")
    cap = share * volume / nav
    constant = linear + k * sigma * np.sqrt(min(value("allowance") * nav / volume, share))
    size = min(cap, 0.5) * np.linspace(0, 1, 60) ** 2  # closer together where the curve is steep
    real = linear + k * sigma * np.sqrt(size * nav / volume)
    data = pd.concat(
        [
            pd.DataFrame({"trade": size, "series": COST_SERIES[0], "value": 1e4 * real}),
            pd.DataFrame({"trade": size, "series": COST_SERIES[1], "value": 1e4 * constant}),
        ],
        ignore_index=True,
    )
    return CostCurve(data, 1e4 * constant, cap)


# ------------------------------------------------------------------------------ scenarios
def kernel(vix_today: float, widths: Sequence[float] = LISTS["b"][1]) -> pd.DataFrame:
    """eq:kernel without the age of the week: weight of a past week against its VIX (1 = same as today)."""
    vix = np.geomspace(9, 85, 120)
    distance = np.log(vix) - np.log(vix_today)
    parts = [
        pd.DataFrame({"vix": vix, "series": width_name(b), "value": np.exp(-(distance**2) / (2 * b**2))})
        for b in widths
    ]
    return pd.concat(parts, ignore_index=True)


def width_name(b: float) -> str:
    return "every week alike" if np.isinf(b) else f"b = {b:.2f}"


# ------------------------------------------------------------------------------ information
VALUES = {"WS_bp": "WS: the week is known", "RP_bp": "RP: scenarios", "EEV_bp": "EEV: the average week"}


def information(results: Results, date: str) -> tuple[pd.DataFrame, dict[str, float]]:
    """WS, RP and EEV of the two-stage model without CVaR on one decision date, with VSS and EVPI."""
    table = results.table("exp_value")
    row = table[table.date == date].iloc[0]
    data = pd.DataFrame({"name": list(VALUES.values()), "value": [float(row[c]) for c in VALUES]})
    return data, {"vss": float(row.VSS_bp), "evpi": float(row.EVPI_bp), "vss_lam": float(row.VSS_lam_bp)}


# ------------------------------------------------------------------------------ tree
def small_tree(branches: int = 2, weeks: int = 3) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Nodes (id, week, place, state, paths) and branches of a drawn tree: no data, only its shape."""
    nodes, links, ids = [(0, 0, 0.5, "today", branches**weeks)], [], {(0, 0): 0}
    for week in range(1, weeks + 1):
        count = branches**week
        for i in range(count):
            node = len(nodes)
            ids[week, i] = node
            state = "calm" if i % branches == 0 else "stress"
            nodes.append((node, week, 1 - (i + 0.5) / count, state, branches ** (weeks - week)))
            links.append((ids[week - 1, i // branches], node))
    table = pd.DataFrame(nodes, columns=["node", "week", "place", "state", "paths"])
    at = table.set_index("node")
    lines = pd.DataFrame(
        [(a, b, at.week[a], at.place[a], at.week[b], at.place[b]) for a, b in links],
        columns=["from", "to", "week", "place", "week2", "place2"],
    )
    return table, lines
