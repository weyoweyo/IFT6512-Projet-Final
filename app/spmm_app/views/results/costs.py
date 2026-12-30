"""Costs and trading: what is left of the gain after trading?"""

from __future__ import annotations

import streamlit as st

from ...charts import figures
from ...content.language import t
from ...services import results as saved
from . import parts


def render() -> None:
    st.title(t("Costs and trading"))
    st.markdown(t("How much does each method trade, and what is left after the costs?"))
    c = parts.controls()

    st.subheader(t("From gross to net"))
    method = parts.one_method("method")
    fig = figures.steps(
        saved.bridge(c.results, c.period, method),
        c.p,
        title="bp of NAV per year",
        label="bp per year",
    )
    parts.figure(
        fig,
        f"bridge_{method}_{c.period}",
        t("Where the gain of {method} goes", method=method),
        "Gains in dollars divided by the mean NAV, per year (100 basis points = 1%). This is an average "
        "and not a compounded return, so it differs from the return of the scoreboard.",
    )

    parts_ = saved.cost_parts(c.results, c.period, c.methods)
    fig = figures.heat(
        parts_,
        c.p,
        row="part",
        column="method",
        rows=[*saved.COST_PARTS.values(), "total"],
        columns=list(c.methods),
        label="Basis points of NAV per year",
        fmt=".0f",
        diverging=False,
    )
    parts.figure(
        fig,
        f"cost_parts_{c.period}",
        "Costs of every method, basis points per year",
        "Market impact grows with the size of a trade compared with the market's volume. "
        "The roll is the cost of moving a futures position to the next contract.",
    )

    st.subheader(t("Over time"))
    turnover = figures.lines(
        saved.rolling_turnover(c.results, c.period, c.methods),
        "value",
        c.p,
        title="share of NAV per week",
        label="Weekly turnover, 13-week mean",
        fmt=".0%",
        zero=True,
        highlight=c.highlight,
        window=c.window,
    )
    parts.figure(
        turnover,
        f"turnover_{c.period}",
        "Turnover",
        "Sum of all purchases and sales of a week as a share of the NAV, averaged over 13 weeks. "
        "With leverage it can be above 100%.",
    )
    paid = figures.lines(
        saved.cumulative_cost(c.results, c.period, c.methods),
        "value",
        c.p,
        title="share of NAV",
        label="Costs paid since the start",
        fmt=".1%",
        zero=True,
        highlight=c.highlight,
        window=c.window,
    )
    parts.figure(
        paid,
        f"cumulative_cost_{c.period}",
        "Costs paid since the start",
        "Every cost of every day, each as a share of that day's NAV, added up.",
    )
