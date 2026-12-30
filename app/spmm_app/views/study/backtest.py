"""Backtest and settings: one week of the simulation, how settings were chosen, and the single test run."""

from __future__ import annotations

import streamlit as st

from ...content.cards.card import Code
from ...content.language import clauses, t
from ...content.setup import LISTS
from ...services import quoted
from ...services.words import plain
from .. import links
from . import parts

QUESTION = """
*What would each method have earned if the fund had followed it every week, and how were its settings chosen
without looking at the answer?*
"""
WEEK = (
    (
        "Decision day, at the close",
        "The method sees prices up to this minute. It gets the book, the forecast, the scenarios and the "
        "limits of the day, and answers with a target book.",
    ),
    (
        "Next day, at the close",
        "The fund trades to the target. It pays spread, fee and market impact on each trade: the full "
        "cost, not the constant one of the models.",
    ),
    (
        "Every day",
        "Positions gain or lose, cash earns the bill rate, short positions pay their fee, and futures "
        "contracts are renewed when they end.",
    ),
    (
        "Next decision day",
        "The book has moved. Its use of the 24 limits is measured with the volatility of the new day. The "
        "next decision starts from there.",
    ),
)
RULES = """
- **Nothing from the future.** A decision uses data up to its own day; the trade takes place one day later.
- **The same world for all.** The seven methods get the same data, forecasts, limits, costs and starting fund
  of
  \\$100 million. The random draws have fixed seeds.
- **Every dollar is counted.** Gains, interest, fees and costs add up to the change of the NAV each day, to
  within a millionth of a dollar. The bridge on the page *Costs and trading* shows it.
- **Costs are always on.**
"""
SCORE = """
Validation compares the candidates with one score, made from the weekly returns over cash $e_w$:

$$S=\\begin{cases}\\bar e\\,/\\,\\mathrm{CVaR}_{95\\%}(-e)&\\text{if }\\bar e\\ge0\\\\[4pt]
\\bar e\\times\\mathrm{CVaR}_{95\\%}(-e)&\\text{if }\\bar e<0\\end{cases}$$
"""
SCORE_READ = """
A gain is divided by the size of the bad weeks, as in a Sharpe ratio. For a loss, a division would reward the
candidate with the larger risk, so the score multiplies instead: a small loss with a small risk scores higher
than a large one.

**A rule against "do nothing".** When most candidates lose, the least bad one is to hold cash. So a candidate
counts only if its volatility is at least half of that of B1 (for the tree alone: of an equal mix of the five
sleeves).
"""
SETTINGS = (  # (setting, name of its list, its value in the page, how it was chosen)
    (
        "Weight of past weeks, $b$ and $\\tau$",
        ("b", "tau"),
        "0.15; ∞",
        "Smallest error of the 5% VaR forecasts for the book of B1",
    ),
    (
        "Number of scenarios, $N$",
        ("n",),
        "«n»",
        "Smallest $N$ with a mean loss below «gap_bp» bp against the full pool and a time below «time_s» "
        "seconds",
    ),
    ("CC: allowed probability, $\\varepsilon$", ("eps",), "«eps»", "Highest score $S$"),
    (
        "SP-CVaR: weight of the CVaR, $\\lambda$",
        ("lam",),
        "«lam»",
        "Highest score $S$ (SP is the same model with $\\lambda=0$)",
    ),
    ("B3: weight of the variance, $\\lambda_{mv}$", ("lam_mv",), "«lam_mv»", "Highest score $S$"),
    (
        "SP-MS: weeks and weight, $H$ and $\\lambda_{ms}$",
        ("H", "lam_ms"),
        "«H»; «lam_ms»",
        "Highest score $S$ of the tree model alone",
    ),
)
EDGE = """
Most of the chosen values lie at the edge of their list, so a longer list might have given another choice. The
lists were fixed in advance and kept: adding values after seeing the winners would only follow the noise
further.
"""
LOG = """
**Every try is on record.** A line is written in a log *before* each validation backtest starts, and none is
ever deleted: «choose_runs» backtests to choose the settings and compare the methods, then «draw_runs» more to
measure the luck of the random draws. (The 16 settings of the tree alone were simulated without this log; all
are saved.) The number matters: among «trials» strategies without any skill, the highest Sharpe ratio would be
about «by_luck» by luck alone, and the highest one found was «best» («best_method») [@Bailey2014].
"""
FREEZE = (
    ("1. Freeze", "All settings are saved with the version of the code, a fingerprint of every source file."),
    (
        "2. Unlock",
        "The program refuses to open the years 2020–2026 unless the settings are frozen and the code is "
        "unchanged.",
    ),
    ("3. Run once", "Each method goes on with the book it held at the end of 2019. A second run is refused."),
)
HONEST = """
**What really happened.** The first attempt stopped on SP-MS because of a programming error: a saved number
was read back as text. The error was fixed without changing any setting, the code was frozen again, and the
test ran to its end; the six other methods gave exactly the same results both times. Later, the whole study
was replayed in a new folder and gave the same numbers. The checks added after the test use validation weeks
only and changed no setting.
"""


def render() -> None:
    results = parts.wiring.results()
    page = parts.page("Backtest and settings", QUESTION, quoted.selection(results))
    st.subheader(t("One week of the backtest"))
    parts.moments(WEEK)
    page.say(RULES)

    st.subheader(t("How settings were chosen"))
    page.say(SCORE)
    page.say(SCORE_READ)
    rows = [
        (
            name,
            page.written(clauses(_tried(key) for key in keys)),
            f"**{page.written(value)}**",
            page.written(how),
        )
        for name, keys, value, how in SETTINGS
    ]
    parts.table(("Setting", "Tried", "Chosen", "Rule"), rows)
    page.say(EDGE)
    page.say(LOG)

    st.subheader(t("The test, run once"))
    parts.moments(FREEZE)
    page.say(HONEST)
    links.to("reliability", "Reliability: how far to trust the results")
    parts.code(
        (
            Code("the simulation", "src/spmm/backtest.py", "run"),
            Code("the score and the rule against holding cash", "src/spmm/metrics.py", "select"),
            Code("the freeze and the test", "src/spmm/experiments/e4.py", "run_test"),
        )
    )


def _tried(name: str) -> str:
    """The candidates of a list, as text."""
    values = LISTS[name][1]
    if name == "lam":  # zero is the method SP
        values = values[1:]
    if name == "eps":
        return ", ".join(f"{100 * v:g}%" for v in values)
    return ", ".join("∞" if v == float("inf") else plain(v) for v in values)
