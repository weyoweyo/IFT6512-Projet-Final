"""Data and universe: the 30 instruments, the sources, the calendar and the three periods."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from ...charts import lessons as figures
from ...content.cards.card import Code
from ...content.language import t
from ...services import decisions, lessons, quoted
from ...services import results as saved
from ...services.words import number
from .. import show
from . import parts

QUESTION = """
*What does the fund trade, where do the data come from, and which years were used for what?*
"""
KINDS = (
    ("US sector ETFs (9)", "full value", "total return, with dividends, minus the bill rate"),
    ("Country ETFs (9)", "full value", "the same; the currency is not hedged"),
    ("Commodity ETFs (6)", "full value", "the same, after the fee of the fund"),
    ("Stock index futures (2)", "margin only", "change of the price"),
    ("US Treasury futures (4)", "margin only", "change of the price"),
)
SOURCES = """
- **Prices, dividends, volumes and the VIX**: Yahoo Finance [@YahooFinance].
- **Treasury-bill rate**: data library of Kenneth French [@FrenchLibrary], the monthly file: the daily one is
  rounded to 0.01% per day, which is far too coarse for a rate.
- **Bond yields**: the zero-coupon curve of the Federal Reserve [@Gurkaynak2007], used by one trading rule.

The files are frozen with a list of hashes; a script downloads them again. This site shows results and the
inputs of 24 weekly decisions. It holds no price, return or volume history: Yahoo's terms do not allow
publishing it.

**Futures need care.** The series jumps on the day when a contract is replaced by the next one, four times a
year. That jump is not a gain. The study replaces the return of the two affected days by one built from a
similar instrument.
"""
WEAK = """
- **Chosen today.** The 30 instruments were chosen in 2026. Funds that were closed before are missing, which
  can flatter every result.
- **Two contract changes were missed** by the repair, on the 10- and 30-year Treasury futures («missed_when»).
  They are false losses of «missed_day» in one day, and cost B2, SP and CC «missed_cost» of the NAV in
  validation. The order of the methods by Sharpe ratio stays the same without them. In the test, one doubtful
  price of the 2-year future («doubtful_when») may have cost «doubtful_cost».
- **Constants set by hand.** Spreads, margins and fees are not quotes of the day. Some of them, such as the
  margins of the futures, were written from memory and not all of them are checked against a source.
- **Closes at different hours.** Funds and futures do not close at the same minute, but the study trades both
  at their close.
"""
CALENDAR = (
    (
        "Monday to Wednesday",
        "The last trading day of the three is the *decision day*. After its close, everything known is "
        "used, and nothing later.",
    ),
    ("Next trading day", "The trades are made at the close, and their full cost is paid."),
    (
        "The days after",
        "The book is held. Gains, interest, fees on short positions and the change of futures contracts "
        "are booked every day.",
    ),
    (
        "One week later",
        "The market has moved the book. If a limit is now broken, the next decision must repair it.",
    ),
)
PERIODS = """
- **Burn-in**: the first estimates of volatility, correlation and skill of the trading rules. No backtest.
- **Validation**: the settings of every method were chosen here. Its results are *in-sample*.
- **Test**: kept aside until everything was frozen, then used to judge.

A *stress* week is one in which the VIX is «vix_stress» or more on the decision day. Validation has only
«stress_v» of them in «weeks» weeks, the test «stress_t» in «weeks_t». The years used to choose the settings
were unusually calm: keep it in mind when reading the results.

The experiments and the lab use 24 weeks of the validation: 12 calm ones and the 12 with the highest VIX, all
called *stress*. The twelfth, 30 September 2015, had a VIX of «vix_last», just below the line.
"""


def render() -> None:
    results = parts.wiring.results()
    facts = {p: saved.period_facts(results, p) for p in ("validation", "test")}
    more = {f"stress_{p[0]}": str(f["stress_decisions"]) for p, f in facts.items()}
    stored = decisions.dates(results)
    more["vix_last"] = number(float(stored[stored.kind == "stress"].vix.min()), 1)
    page = parts.page("Data and universe", QUESTION, more | quoted.weak_data())

    st.subheader(t("Thirty instruments"))
    parts.table(("Group", "Cash needed", "Return used"), KINDS)
    table = pd.DataFrame(results.facts("universe")["instruments"])
    table = table.assign(rules=[", ".join(s) for s in table.sleeves])[
        ["ticker", "group", "type", "currency", "rules", "first_date"]
    ]
    names = {
        "ticker": ("Symbol", "Symbol of Yahoo Finance"),
        "group": ("Group", None),
        "type": ("Type", None),
        "currency": ("Currency", "Currency of the risk: limits apply to each foreign currency"),
        "rules": ("Trading rules", "The sleeves that give this instrument a score"),
        "first_date": ("Data since", None),
    }
    with st.expander(t("The list of the 30 instruments")):
        show.table(table, "instruments", names=names)

    st.subheader(t("Sources"))
    page.say(SOURCES)
    st.markdown(t("##### What is weak in these data"))
    page.say(WEAK)

    st.subheader(t("One week"))
    parts.moments(CALENDAR)

    st.subheader(t("Three periods"))
    bands = pd.concat([saved.stress_bands(results, p) for p in ("validation", "test")], ignore_index=True)
    show.figure(
        figures.periods(lessons.periods(results), bands, page.p),
        "periods",
        "What each period was used for",
        "Red: stress weeks of validation and test. The burn-in years hold stress weeks too (2008, 2011); "
        "they are not drawn, because no backtest was run on them.",
    )
    page.say(PERIODS)
    parts.code(
        (
            Code("the prepared data and the lock on the test years", "src/spmm/data/panel.py", "build_panel"),
            Code("the decision days", "src/spmm/data/calendar.py", "decision_days"),
            Code("the repair of the futures", "src/spmm/data/panel.py", "repaired_futures_return"),
        )
    )
