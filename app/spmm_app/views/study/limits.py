"""Limits and costs: what the fund may hold, how fast it may trade, and what a trade costs."""

from __future__ import annotations

import streamlit as st

from ...charts import studies
from ...content.cards.card import Code
from ...content.language import t
from ...services import decisions, lessons
from ...services.words import number, percent
from .. import show
from . import parts

QUESTION = """
*What is the fund allowed to hold, and what does it pay to change its book?*
"""
LIMITS = """
Every position is a share of the NAV, positive when long and negative when short, split into $x^+\\ge0$ and
$x^-\\ge0$. A book is allowed when

$$B^+x^++B^-x^-\\le\\mathbf{1},$$

where each of the 24 rows is one limit divided by its cap, so that 1 always means *fully used*.
"""
ROWS = (
    (
        "Leverage",
        "1",
        "Sum of all positions, long and short, each one weighted by its volatility",
        "«leverage» times the NAV",
    ),
    (
        "Capital",
        "1",
        "Cash used: the full value of a long ETF, half of a short one, the margin of a future",
        "90% of the NAV",
    ),
    (
        "Net exposure by class",
        "6",
        "Long minus short, both ways, in shares, bonds and commodities, weighted by volatility",
        "«class_cap» times the NAV",
    ),
    (
        "Net exposure by currency",
        "16",
        "Long minus short, both ways, in eight foreign currencies",
        "«currency_cap» times the NAV",
    ),
)
WEIGHTS = """
**Risk weights.** In the leverage and class limits, an instrument with a volatility of 15% per year counts
once, one with 30% twice. When markets become nervous the weights rise, and the same book uses more of its
limits: this is how a calm book can break a limit without any trade.

**Two caps per instrument.** A trade is at most 10% of the usual daily volume of the instrument (median of
«volume_days» days), so that it fits in one day. A position is at most «position_multiple» such trades, and at
most «risk_cap» of risk-weighted exposure: without this second cap, the models put most of the book in a few
instruments.
"""
COST = """
For each unit traded, the backtest charges half of the bid–ask spread, a fee, and a market impact that grows
with the square root of the trade [@Toth2011]:

$$\\begin{aligned}\\text{cost per unit}=\\;&\\tfrac12\\,\\text{spread}+\\text{fee}\\\\
&+0.7\\;\\sigma_{\\text{day}}\\sqrt{\\frac{\\text{trade}}{\\text{daily volume}}}\\end{aligned}$$

A cost that grows with the trade is not linear. To stay linear, the optimization models use **one constant**
$c_i$ per instrument: the cost of a trade of 1% of the NAV. So they find small trades a little too dear and
large ones too cheap; the backtest then charges the true cost to all methods alike.
"""
OTHER = """
**Other costs.** Short ETF positions pay 0.5% per year. Futures are moved to the next contract four times a
year, which costs a spread and two fees. Costs are never switched off in this study, and the lab does not
allow it either.

**Simpler than in a real fund.** The fund earns the bill rate on all its cash, also on margins and on what
short sales bring in; a broker keeps a part. Every short ETF pays the same 0.5%, although some are dear to
borrow, or cannot be borrowed. Every order is filled in full at one closing price. Each of these can flatter
the results.
"""


def render() -> None:
    page = parts.page("Limits and costs", QUESTION)
    st.subheader(t("Twenty-four limits"))
    page.say(LIMITS)
    rows = [(f"**{t(a)}**", n, text, page.written(cap)) for a, n, text, cap in ROWS]
    parts.table(("Limit", "Rows", "What it counts", "Cap"), rows)
    page.say(WEIGHTS)

    st.subheader(t("What a trade costs"))
    page.say(COST)
    _curve(page)
    page.say(OTHER)
    parts.code(
        (
            Code("the 24 limits and the caps", "src/spmm/limits.py", "build_limits"),
            Code("the constant cost of the models", "src/spmm/costs.py", "optimization_costs"),
            Code("the cost charged by the backtest", "src/spmm/costs.py", "realized_cost"),
        )
    )


def _curve(page: parts.Page) -> None:
    row = st.container(horizontal=True, gap="medium")
    with row:
        date = parts.week(page.results, "Week")
        names = lessons.tickers(page.results)
        ticker = st.selectbox(
            t("Instrument"), names, index=names.index("EWG"), **show.linked("instrument"), width=160
        )
        size = st.select_slider(
            t("Fund size"),
            [10, 50, 100, 500, 1000, 5000],
            value=100,
            format_func=lambda m: f"${m:,}M",
            key="size",
            width=260,
        )
    curve = lessons.cost_curve(page.results, date, ticker, 1e6 * size)
    kind = "stress" if decisions.dates(page.results).set_index("date").kind[date] == "stress" else "calm"
    show.figure(
        studies.curves(
            curve.data,
            page.p,
            x="trade",
            order=lessons.COST_SERIES,
            x_title="size of the trade, share of the NAV",
            title="basis points of the trade",
            label="Cost per unit traded",
            fmt=".1f",
            axis_format=",.0f",
            x_format=".1%" if curve.cap < 0.05 else ".0%",
            y_domain=(0.0, 1.1 * float(curve.data.value.max())),
            height=300,
        ),
        "cost_curve",
        t("Cost of trading {ticker} on {date} (a {kind} date)", ticker=ticker, date=date, kind=kind),
        t(
            "The curve ends at the largest trade allowed, {largest} of the NAV{stops}. The models count "
            "{constant} bp whatever the size. A larger fund pays more: its trades weigh more in "
            "the same market.",
            largest=percent(min(curve.cap, 0.5), 1),
            stops=" (the figure stops at 50%)" if curve.cap > 0.5 else "",
            constant=number(curve.constant_bp, 1),
        ),
    )
