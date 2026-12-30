"""Signals and forecast: five trading rules, their skill, and the forecast alpha that every model uses."""

from __future__ import annotations

import streamlit as st

from ...content import formulas
from ...content.cards.card import Code
from ...content.language import t
from ...services import lessons
from ...services.words import number, percent
from .. import show
from . import parts

QUESTION = """
*How do five trading rules become one number per instrument: the return expected over the next week?*
"""
VOLATILITY = """
The variance of the daily excess return $r_{i,d}$ is updated every day,
$\\varsigma^2_{i,d}=\\phi\\,\\varsigma^2_{i,d-1} +(1-\\phi)\\,r^2_{i,d-1}$ with $\\phi$ = «phi»: a day counts
a little less with every day that passes. The forecast for a week of five trading days is
"""
VOLATILITY_READ = """
$\\sqrt5$ turns a day into a week. The last two terms are a floor: half of the usual volatility of the
instrument ($\\mathrm{med}$ is the median of its past values), and 1% per year. Without it, a very quiet month
would make a position huge.
"""
SLEEVES = (
    (
        "BETA",
        "21",
        "holds everything long, with the same share of risk for shares, bonds and commodities",
        "@Maillard2010",
    ),
    (
        "TREND",
        "12",
        "buys what rose over the last 1, 3 and 12 months and sells what fell",
        "@Moskowitz2012",
    ),
    (
        "CARRY",
        "19",
        "buys what earns most if prices do not move: dividends, yields, the cost of holding futures",
        "@Koijen2018",
    ),
    ("COUNTRY", "11", "prefers stock markets with recent gains after four weak years", "@Asness2013"),
    ("SECTOR", "9", "buys the US sectors that rose most over 6 and 12 months", "@Moskowitz1999"),
)
SCORES = """
Each rule (*sleeve*) $k$ gives each instrument a score $Z^k_{i,t}$ between −2 and 2: positive to buy, negative
to sell, 0 for no opinion.
"""
SKILL = """
The *information coefficient* (IC) says how much a score has been worth. It is the slope of a regression of
past weekly returns, divided by their forecast volatility, on past scores:
"""
SKILL_READ = """
An IC of 0.03 means that a score of 1 was followed, on average, by a gain of 0.03 weekly standard deviations.
The history of one rule is short and noisy, so the second line pulls each IC toward the average of the five;
the rule's own past weighs more than this average only after «prior_weeks» weeks. A negative IC becomes zero:
a rule that failed is ignored, not traded in reverse. Only weeks that are finished on the decision day are
used.
"""
FORECAST = "The rule *alpha is volatility times IC times score* [@Grinold1994] puts the pieces together:"
FORECAST_READ = """
The score gives a direction, the IC turns it into a number of standard deviations, and $\\hat\\sigma$ turns
that into a return. $\\vartheta$ = «theta», fixed in advance, cuts every forecast by half: the five rules
overlap, and their past results flatter them. The weights $q_{k,t}$ are 1, except in SP-MS, where the
multistage model chooses them.
"""
WEAK = """
The forecasts are weak: the whole expected gain of a book is a few percent of its weekly volatility. The table
shows each rule alone, scaled to a volatility of 10% per year. Before 2013, four of the five rules had a
positive Sharpe ratio before trading costs, and three after them. During validation, only BETA still had one
after costs. **Every method of this study must live with these forecasts, and treats them as known.**
"""
COLUMNS = {
    "period": (None, "Years", ""),
    "sleeve": (None, "Rule", ""),
    "gross Sharpe": (".2f", "Sharpe before costs", ""),
    "net Sharpe": (".2f", "Sharpe after costs", ""),
    "cost bp/yr": (".0f", "Costs, bp per year", ""),
    "IC end": (".3f", "IC at the end", "Information coefficient at the end of the period"),
}


def render() -> None:
    page = parts.page("Signals and forecast", QUESTION)
    st.subheader(t("1. How much does an instrument move?"))
    page.say(VOLATILITY)
    parts.formula(formulas.VOLATILITY)
    page.say(VOLATILITY_READ)

    st.subheader(t("2. Five trading rules give scores"))
    page.say(SCORES)
    rows = [
        (t("**{rule}**  \n{count} instruments", rule=a, count=n), text, page.written(ref))
        for a, n, text, ref in SLEEVES
    ]
    parts.boxes(rows, (3, 6, 4))

    st.subheader(t("3. What is a score worth?"))
    page.say(SKILL)
    parts.formula(formulas.IC)
    page.say(SKILL_READ)

    st.subheader(t("4. The forecast"))
    page.say(FORECAST)
    parts.formula(formulas.ALPHA)
    page.say(FORECAST_READ)

    st.subheader(t("A worked example"))
    _example(page)

    st.subheader(t("How good are the forecasts?"))
    page.say(WEAK)
    formats = {c: fmt for c, (fmt, _, _) in COLUMNS.items() if fmt}
    names = {c: (title, meaning or None) for c, (_, title, meaning) in COLUMNS.items()}
    show.table(page.results.table("tables/table2_sleeves")[list(COLUMNS)], "sleeves_alone", formats, names)
    parts.code(
        (
            Code("volatility", "src/spmm/risk.py", "ewma_variance"),
            Code("the IC and the forecast", "src/spmm/signals.py", "Signals"),
            Code("one of the five rules", "src/spmm/sleeves/trend.py", "score"),
        )
    )


def _example(page: parts.Page) -> None:
    row = st.container(horizontal=True, gap="medium")
    with row:
        date = parts.week(page.results, "Week", "2013-01-02")
        names = lessons.tickers(page.results)
        ticker = st.selectbox(
            t("Instrument"), names, index=names.index("ES=F"), **show.linked("instrument"), width=160
        )
    rows, total = lessons.forecast(page.results, date, ticker)
    head = ("Rule", "Score $Z^k$", "IC", "$\\vartheta\\,\\hat\\sigma\\,\\mathrm{IC}_k Z^k$, bp")
    lines = [(r.sleeve, number(r.score, 3), number(r.ic, 4), number(r.part, 1)) for r in rows.itertuples()]
    parts.table(head, [*lines, ("**Sum: the forecast α**", "", "", f"**{number(total['alpha_bp'], 1)}**")])
    alpha, sigma = total["alpha_bp"], total["sigma"]
    st.markdown(
        t(
            "With a weekly volatility $\\hat\\sigma$ of {sigma}, the forecast says that {ticker} will "
            "earn {alpha} basis points {side} than cash over the week. That is {share} of its "
            "weekly volatility: tiny, which is why the way a method handles risk matters so much.",
            sigma=percent(sigma, 2),
            ticker=ticker,
            alpha=number(abs(alpha), 1),
            side="more" if alpha >= 0 else "less",
            share=percent(abs(alpha) / 1e4 / sigma, 1),
        )
    )
