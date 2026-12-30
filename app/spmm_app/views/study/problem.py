"""Problem: why a leveraged fund must think about next week, and the ways to do it."""

from __future__ import annotations

import streamlit as st

from ...content.cards.card import Code
from ...content.language import t
from . import parts

QUESTION = """
*Why does the way a fund looks at next week matter, when nobody can predict it?*
"""
DECISION = """
A fund of \\$100 million holds 30 instruments: US sector, country and commodity funds bought on the stock
exchange (ETFs), and futures on two stock indexes and four US Treasury bonds. Five trading rules, called
*sleeves*, say which instruments look attractive. Once a week, after the market closes, the fund decides
what to buy and sell. The result is one combined portfolio: the *book*.

Futures need little cash, so the book can be larger than the fund (*leverage*). That is useful and
dangerous: a loss counts several times. So the fund obeys 24 risk limits, and it pays a cost on every trade.
"""
EXAMPLE = """
Suppose the positions are worth **3 times** the fund, and the limit is 4 times.
"""
STEPS = (
    ("Today", "Positions of 3 for a fund of 1. The limit is 4: all is well."),
    (
        "The market falls by 10%",
        "The loss is 0.3. The positions are now worth 2.7 and the fund 0.7: almost 3.9 times.",
    ),
    (
        "Markets become twice as nervous",
        "The limit counts each position by its volatility, so only about 2 times is now allowed.",
    ),
    ("The fund must sell", "About half of its positions, in a nervous market, where selling costs more."),
)
AFTER_EXAMPLE = """
A model that looks at the *average* week never sees this. The average week is calm: it asks for no sale and
costs nothing. Forced sales of this kind have hurt real funds, and they hit many funds at the same time
[@Brunnermeier2009; @Khandani2011].
"""
WAYS = (
    (
        "Use the average",
        "B2, and B3 with a variance",
        "Replace the unknown week by its mean. Simple and fast, but blind to the bad weeks. B3 adds one "
        "number for the spread: the variance [@Markowitz1952].",
    ),
    (
        "Bound a probability",
        "CC",
        "Accept that something can go wrong, but rarely: the probability that a limit breaks must stay "
        "below a small number ε. This is a *chance constraint* [@Charnes1959].",
    ),
    (
        "Plan the correction",
        "SP, SP-CVaR",
        "Decide today, see the week, then correct at a cost. Today's decision counts the cost of the "
        "corrections. The later decision is called *recourse* [@Dantzig1955].",
    ),
    (
        "Plan several corrections",
        "SP-MS",
        "The same over several weeks, on a tree of possible futures. Each decision uses only what is known "
        "at its date [@Birge2011, section 3.4].",
    ),
)
QUESTIONS = """
1. Do many possible next weeks give a better portfolio than the average week? The *value of the stochastic
   solution* (VSS) measures it on «weeks» weeks.
2. Which way of controlling risk works: a cap on a probability, a price on the largest losses (CVaR), or
   planned forced trades?
3. Does planning several weeks ahead help, and which algorithm solves such a model?
4. After all costs, do these models do better than simple methods?

The study does not invent new trading rules, and it accepts "no" as an answer. Stochastic programming has a
long record in insurance and asset allocation [@Carino1994; @Dantzig1993], and it has been used for leveraged
portfolios [@Valladao2018]. The report found no published model that combines several trading rules in one
leveraged book and treats forced selling as recourse.
"""


def render() -> None:
    page = parts.page("Problem", QUESTION)
    st.subheader(t("The decision"))
    page.say(DECISION)
    st.subheader(t("A small example"))
    page.say(EXAMPLE)
    parts.moments(STEPS)
    page.say(AFTER_EXAMPLE)
    st.subheader(t("Four ways to face an unknown week"))
    parts.boxes([(f"**{t(a)}**  \n{t(b)}", page.written(c)) for a, b, c in WAYS], (3, 8))
    st.subheader(t("The four questions of the study"))
    page.say(QUESTIONS)
    parts.code(
        (
            Code("one weekly decision, for every method", "src/spmm/methods.py", "WeekContext"),
            Code("the week of the backtest", "src/spmm/backtest.py", "run"),
        )
    )
