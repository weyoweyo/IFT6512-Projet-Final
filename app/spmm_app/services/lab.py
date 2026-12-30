"""The decision lab: what a visitor asks for, as requests; and what the solved books say, as tables.

Nothing is solved here. Every method is solved from its own request, which holds only the settings that
this method reads, so that a change of another method's setting does not solve it again.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from ..content import setup
from ..content.methods import METHODS
from ..ports import (
    STUDY,
    Decision,
    DecisionDate,
    DecisionRequest,
    Judged,
    PortError,
    Results,
    SavedDecision,
)
from . import decisions
from .decisions import SMALL, tail
from .words import number, percent

BP = 1e4
STOP = 0.01  # bp of NAV: the search of CC stops when no book can be cheaper by more than this
SEEN = 5e-3  # smallest position that a table with two decimals can show
# What every method depends on: the forecast (B1 only when it is judged), the fund, its limits and costs.
FUND = ("theta", "sleeve_weights", "leverage", "trade_share", "cost_multiplier")
OWN = {  # and the settings of each one
    "B1": (),
    "B2": ("n",),
    "B3": ("lam_mv",),
    "CC": ("eps", "cc_form", "n_chance"),
    "SP": ("n",),
    "SP-CVaR": ("n", "lam", "beta"),
    "SP-MS": ("n", "lam", "beta", "lam_ms", "H", "tree_no", "cap_from_tree"),
}

STATUS = {
    "optimal": "within 0.01 bp of NAV of the smallest cost",
    "time_limit": "stopped after 60 seconds: a better book may exist",
}


def frozen_values(results: Results) -> dict[str, object]:
    """Every setting of the lab at the value that the study used."""
    chosen = results.manifest().settings
    return {
        "theta": setup.value("theta"),
        "sleeve_weights": (1.0,) * len(decisions.SLEEVES),
        "lam": float(chosen["lam"]),
        "lam_mv": float(chosen["lam_mv"]),
        "lam_ms": float(chosen["lam_ms"]),
        "beta": setup.value("beta"),
        "eps": float(chosen["eps"]),
        "cc_form": str(chosen["cc_form"]),
        "n": int(chosen["n"]),
        "n_chance": 250,
        "H": int(chosen["H"]),
        "tree_no": 1,
        "cap_from_tree": True,
        "leverage": setup.value("leverage"),
        "trade_share": setup.value("trade_share"),
        "cost_multiplier": 1.0,
    }


@dataclass(frozen=True)
class Choice:
    """The form as it was when the visitor pressed Solve."""

    date: str
    methods: tuple[str, ...]  # in the fixed order
    start: str
    nav: float | None  # None: as in the study
    n: int  # scenarios on which every book is judged
    changes: Mapping[str, object] = field(default_factory=dict)  # only what differs from the study

    def request(self, method: str) -> DecisionRequest:
        used = (*FUND, *OWN[method])
        return DecisionRequest.of(
            self.date, method, self.start, self.nav, **{k: v for k, v in self.changes.items() if k in used}
        )

    def information(self) -> DecisionRequest:
        """VSS and EVPI are about SP: its starting book, and the price of CVaR for the last one."""
        used = (*FUND, "n", "lam", "beta")
        return DecisionRequest.of(
            self.date, "SP", self.start, self.nav, **{k: v for k, v in self.changes.items() if k in used}
        )

    @property
    def as_in_the_study(self) -> bool:
        return self.nav is None and not self.changes


def choose(
    results: Results, date: str, methods: Sequence[str], start: str, nav: float | None, values: Mapping
) -> Choice:
    """The choice of a form that gives a value to every setting."""
    frozen = frozen_values(results)
    if set(values) != set(frozen):
        raise PortError(f"the form and the settings differ: {sorted(set(values) ^ set(frozen))}")
    changes = {k: v for k, v in values.items() if v != frozen[k]}
    kept = tuple(m for m in METHODS if m in methods)
    return Choice(date, kept, start, nav, int(values["n"]), changes)


def unused(choice: Choice) -> list[str]:
    """Changed settings that none of the chosen methods reads (the number of scenarios judges every book)."""
    read = {"n", *FUND}.union(*(OWN[m] for m in choice.methods))
    return [k for k in choice.changes if k not in read]


@dataclass(frozen=True, eq=False)
class Solved:
    """A method in the lab: its book, how the book fares next week, and the book of the study."""

    decision: Decision
    judged: Judged
    study: np.ndarray | None  # the frozen settings from the same starting book; None on another date

    @property
    def distance(self) -> float | None:
        """Sum of the differences of the positions with the book of the study, in multiples of NAV."""
        return None if self.study is None else float(np.abs(self.decision.book - self.study).sum())


def as_good(s: Solved) -> bool:
    """Whether the book of CC costs the model what the book of the study costs it, within the
    distance at which its search stops: then both are answers of the same search."""
    d = s.decision

    def cost(book: np.ndarray) -> float:
        fees = d.unit_cost @ np.abs(book - d.start) + d.short_fee @ np.maximum(-book, 0.0)
        return BP * float(fees - d.forecast @ book)

    return abs(cost(d.book) - cost(s.study)) <= 1.01 * STOP


def study_book(saved: SavedDecision, start: str) -> np.ndarray:
    return saved.book if start == STUDY else saved.from_cash


def days(known: Sequence[DecisionDate], results: Results) -> pd.DataFrame:
    """The weeks that can be solved: date, label, vix and whether the study's own book is stored."""
    stored = decisions.dates(results).set_index("date").kind
    kinds = [stored.get(d.date, "stress" if d.stressed else "calm") for d in known]
    return pd.DataFrame(
        {
            "date": [d.date for d in known],
            "label": [f"{d.date} {k}" for d, k in zip(known, kinds, strict=True)],
            "vix": [d.vix for d in known],
            "stored": [d.date in stored.index for d in known],
        }
    )


# ------------------------------------------------------------------------------ tables
def summary(solved: Mapping[str, Solved]) -> pd.DataFrame:
    """One row per method: the book, what it is expected to earn and cost, and its scenarios."""
    rows = []
    for m, s in solved.items():
        d, traded = s.decision, np.abs(s.decision.trades)
        _, cvar = tail(s.judged.loss, 0.95)
        rows.append(
            {
                "method": m,
                "leverage": float(d.usage[0]) * d.leverage_limit,
                "held": int((np.abs(d.book) >= SMALL).sum()),
                "traded": float(traded.sum()),
                "gain": BP * float(d.forecast @ d.book),
                "cost": BP * float(d.unit_cost @ traded + d.short_fee @ np.maximum(-d.book, 0.0)),
                "cvar": cvar,
                "broken": float(s.judged.broken.mean()),
                "distance": np.nan if s.distance is None else s.distance,
                "seconds": d.seconds,
            }
        )
    return pd.DataFrame(rows)


def books(solved: Mapping[str, Solved], results: Results) -> pd.DataFrame:
    """Position of each instrument in each book. What would be written as 0.00 is left out."""
    named = _instruments(results)
    wide = pd.DataFrame({m: s.decision.book for m, s in solved.items()}, index=named.ticker)
    out = wide.rename_axis("instrument").reset_index().melt("instrument", var_name="method")
    out = out[out.value.abs() >= SEEN].merge(named.rename(columns={"ticker": "instrument"}), on="instrument")
    place = {t: i for i, t in enumerate(named.ticker)}
    return out.sort_values("instrument", key=lambda s: s.map(place), kind="stable").reset_index(drop=True)


def limits(solved: Mapping[str, Solved], results: Results) -> pd.DataFrame:
    """Share of each limit that each book uses. A net limit that a book uses the other way counts as 0."""
    names = results.facts("universe")["limits"]
    wide = pd.DataFrame({m: np.maximum(s.decision.usage, 0.0) for m, s in solved.items()}, index=names)
    used = wide[(wide >= 0.005).any(axis=1)]
    return used.rename_axis("limit").reset_index().melt("limit", var_name="method")


def trades(s: Solved, results: Results) -> pd.DataFrame:
    """From the starting book to the new one: trade, share of the largest trade allowed, cost."""
    d, named = s.decision, _instruments(results)
    traded = np.abs(d.trades)
    out = pd.DataFrame(
        {
            "ticker": named.ticker,
            "class": named["class"],
            "before": d.start,
            "after": d.book,
            "trade": d.trades,
            "millions": d.trades * d.nav / 1e6,
            "of_cap": traded / d.trade_cap,
            "cost": BP * d.unit_cost * traded,
        }
    )
    return out[out[["before", "after", "trade"]].abs().max(axis=1) >= SMALL].reset_index(drop=True)


def at_a_cap(s: Solved) -> tuple[int, int]:
    """Instruments whose trade, and whose position, is at its cap."""
    d = s.decision
    trade = (np.abs(d.trades) >= d.trade_cap * (1 - 1e-6)) & (d.trade_cap > SMALL)
    position = (np.abs(d.book) >= d.position_cap * (1 - 1e-6)) & (d.position_cap > SMALL)
    return int(trade.sum()), int(position.sum())


def outcomes(solved: Mapping[str, Solved]) -> pd.DataFrame:
    """The loss of each book in each scenario of the week."""
    parts = [
        pd.DataFrame(
            {
                "method": m,
                "scenario": np.arange(1, len(s.judged.loss) + 1),
                "loss": s.judged.loss,
                "broken": s.judged.broken,
            }
        )
        for m, s in solved.items()
    ]
    return pd.concat(parts, ignore_index=True)


def tails(solved: Mapping[str, Solved], beta: float) -> pd.DataFrame:
    """Mean, VaR and CVaR of the loss; share of scenarios that break a limit, before and after help."""
    rows = []
    for m, s in solved.items():
        var, cvar = tail(s.judged.loss, beta)
        j = s.judged
        rows.append((m, float(j.loss.mean()), var, cvar, float(j.broken.mean()), float(j.stuck.mean())))
    return pd.DataFrame(rows, columns=["method", "mean", "var", "cvar", "broken", "stuck"])


def worth(s: Solved) -> pd.DataFrame:
    """The method's own objective with its sign turned, as on the page of the methods."""
    return decisions.bridge(s.judged.terms)


def advice(s: Solved) -> tuple[pd.DataFrame, float] | None:
    """SP-MS: what its tree decided for each sleeve, and the leverage cap that follows."""
    info = s.decision.info
    if "leverage_cap" not in info:
        return None
    money = np.array([float(info[f"ms_a{k}"]) for k in range(len(decisions.SLEEVES))])
    return decisions.advised(money), float(info["leverage_cap"])


def _instruments(results: Results) -> pd.DataFrame:
    rows = results.facts("universe")["instruments"]
    return pd.DataFrame({"ticker": [r["ticker"] for r in rows], "class": [r["group"] for r in rows]})


def reported(s: Solved) -> list[tuple[str, str]]:
    """What the solver and the method say about the solve."""
    d, info = s.decision, s.decision.info
    rows = [("Time of the solve", f"{number(d.seconds, 2)} s"), ("Inputs", d.source)]
    if "status" in info:
        form = "integer program" if info["form"] == "A" else "linear program"
        rows += [
            ("Form of CC", f"{info['form']}, {form}"),
            ("End of the search", STATUS.get(str(info["status"]), str(info["status"]))),
            ("Scenarios given up", str(int(info["given_up"]))),
            ("Share of its own scenarios that break a limit", percent(float(info["in_sample_breach"]))),
        ]
    if "ex_ante_vol" in info:
        rows.append(("Volatility that the model expects, per year", percent(float(info["ex_ante_vol"]))))
    if "vol_scale" in info:
        rows += [
            ("Scale that brings the book to its volatility target", number(float(info["vol_scale"]), 2)),
            ("Divided by this number to respect the limits", number(float(info["cut"]), 2)),
        ]
    if "forced_share" in info:
        rows.append(("Scenarios in which the plan trades again", percent(float(info["forced_share"]), 0)))
    if info.get("slack_today", 0.0) > 1e-9:
        rows.append(("Still above a limit after today's trades", number(float(info["slack_today"]), 3)))
    return rows
