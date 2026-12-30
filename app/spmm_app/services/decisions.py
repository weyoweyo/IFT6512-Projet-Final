"""One saved decision, explained: the book, the parts of the objective, the limits and the loss by scenario.

Everything is read from the decision store (``lab/`` in the bundle): 24 validation weeks, all seven methods.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..content.methods import METHODS
from ..ports import PortError, Results
from . import results as saved

SMALL = 5e-4  # positions and trades below 0.05% of NAV are not listed
SLEEVES = ("BETA", "TREND", "CARRY", "COUNTRY", "SECTOR")
TERMS = {  # column of lab/terms -> (name, its sign in "what the decision is worth to the model")
    "gain_bp": ("expected gain", 1),
    "cost_bp": ("trading cost", -1),
    "fee_bp": ("short-sale fee", -1),
    "variance_bp": ("price of the variance", -1),
    "cvar_bp": ("price of the CVaR", -1),
    "later_bp": ("forced trades and penalties", -1),
}


@dataclass(frozen=True, eq=False)
class Explained:
    date: str
    method: str
    vix: float
    stressed: bool
    nav: float
    positions: pd.DataFrame  # ticker, class, before, after, trade; only what is held or traded
    worth: pd.DataFrame  # step, value (bp of NAV), kind: the terms of the objective with a plus for a gain
    limits: pd.DataFrame  # limit, before, after: the most used ones
    loss: np.ndarray  # (100,) weekly loss of the new book in each scenario, share of NAV
    broken: np.ndarray  # (100,) whether that scenario breaks a limit before any forced trade
    advice: pd.DataFrame | None  # SP-MS: sleeve, money (share of wealth), weight in the forecast
    cap: float | None  # SP-MS: the leverage that the tree allows

    @property
    def kind(self) -> str:
        return "stress" if self.stressed else "calm"

    @property
    def leverage(self) -> tuple[float, float]:
        """Risk-weighted leverage before and after the decision (4 is the limit)."""
        row = self._usage.loc["leverage"]
        return 4 * float(row.before), 4 * float(row.after)

    @property
    def _usage(self) -> pd.DataFrame:
        return self.limits.set_index("limit")


def dates(results: Results) -> pd.DataFrame:
    """The 24 stored dates: date (text), kind (calm or stress), vix."""
    d = results.table("lab/dates")
    return pd.DataFrame({"date": d.date.dt.strftime("%Y-%m-%d"), "kind": d.kind, "vix": d.vix})


def explain(results: Results, date: str, method: str) -> Explained:
    """What ``method`` decided on a stored date."""
    known = dates(results)
    if date not in set(known.date):
        raise PortError(f"{date} is not one of the {len(known)} stored dates")
    i, k = int(known.index[known.date == date][0]), METHODS.index(method)
    books, more = results.arrays("lab/saved"), results.arrays("lab/explained")
    universe = results.facts("universe")

    before, after = books["start"][i, k], books["book"][i, k]
    positions = pd.DataFrame(
        {
            "ticker": [r["ticker"] for r in universe["instruments"]],
            "class": [r["group"] for r in universe["instruments"]],
            "before": before,
            "after": after,
            "trade": after - before,
        }
    )
    held = positions[["before", "after", "trade"]].abs().max(axis=1) >= SMALL
    # a net limit that the book uses the other way (long for a short limit) is a negative share: not used
    used = {n: np.maximum(more[n][i, k], 0.0) for n in ("usage_before", "usage")}
    usage = pd.DataFrame(
        {"limit": universe["limits"], "before": used["usage_before"], "after": used["usage"]}
    )
    row = results.table("lab/dates").iloc[i]
    advice, cap = _advice(results, date) if method == "SP-MS" else (None, None)
    return Explained(
        date=date,
        method=method,
        vix=float(row.vix),
        stressed=row.kind == "stress",
        nav=float(books["nav"][i, k]),
        positions=positions[held].reset_index(drop=True),
        worth=_worth(results, date, method),
        limits=usage,
        loss=more["loss"][i, k],
        broken=more["broken"][i, k].astype(bool),
        advice=advice,
        cap=cap,
    )


def _worth(results: Results, date: str, method: str) -> pd.DataFrame:
    """The objective with its sign turned: gains up, costs and risk down, and what remains."""
    terms = results.table("lab/terms")
    return bridge(terms[(terms.date == date) & (terms.method == method)].iloc[0])


def bridge(terms: Mapping[str, float]) -> pd.DataFrame:
    """The parts of an objective (``TERMS``, in basis points) as the steps of a figure."""
    rows = []
    for column, (name, sign) in TERMS.items():
        value = sign * float(terms[column])
        if np.isfinite(value) and (abs(value) >= 5e-3 or column in ("gain_bp", "cost_bp")):
            rows.append((name, value, "change"))
    rows.append(("what remains", sum(v for _, v, _ in rows), "total"))
    return pd.DataFrame(rows, columns=["step", "value", "kind"])


def _advice(results: Results, date: str) -> tuple[pd.DataFrame, float]:
    """The first decision of the tree on that date: money per sleeve, and the weights that follow from it."""
    w = saved.weekly(results, "validation", ["SP-MS"])
    row = w[w.date == date].iloc[0]
    money = np.array([float(row[f"m_ms_a{k}"]) for k in range(len(SLEEVES))])
    return advised(money), float(row.m_leverage_cap)


def advised(money: np.ndarray) -> pd.DataFrame:
    """Money that the tree gives to each sleeve, and the weight of the sleeve in the forecast."""
    mean = money.mean()
    weight = money / mean if mean > 1e-9 else np.zeros(len(money))
    return pd.DataFrame({"sleeve": SLEEVES, "money": money, "weight": weight})


def most_used(e: Explained, count: int = 6) -> pd.DataFrame:
    """The limits that the new book uses most, largest first."""
    shown = e.limits[e.limits[["before", "after"]].max(axis=1) >= 0.005]
    return shown.sort_values("after", ascending=False, kind="stable").head(count).reset_index(drop=True)


def tail(loss: np.ndarray, beta: float) -> tuple[float, float]:
    """VaR and CVaR of equally likely losses, by the formula of Rockafellar and Uryasev."""
    ordered = np.sort(np.asarray(loss, float))
    n = len(ordered)
    var = float(ordered[int(np.ceil(beta * n - 1e-9)) - 1])
    return var, var + float(np.maximum(ordered - var, 0).sum()) / (n * (1 - beta))
