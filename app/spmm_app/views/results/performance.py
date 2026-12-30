"""Performance: did it earn more than cash, and at what pain?"""

from __future__ import annotations

import streamlit as st

from ...charts import figures
from ...content.language import t
from ...services import results as saved
from . import parts

GREY_BANDS = "Grey bands: stress weeks (VIX at 25 or more on the decision day)."


def render() -> None:
    st.title(t("Performance"))
    st.markdown(t("Did a method earn more than Treasury bills, and how deep did it fall on the way?"))
    c = parts.controls()
    bands = saved.stress_bands(c.results, c.period)
    shared = {"highlight": c.highlight, "bands": bands, "window": c.window}

    wealth = figures.lines(
        saved.wealth(c.results, c.period, c.methods),
        "value",
        c.p,
        title="value of $1, log scale",
        label="Value of $1",
        log=True,
        height=360,
        **shared,
    )
    parts.figure(
        wealth,
        f"wealth_{c.period}",
        "Value of one dollar, after all costs",
        t(
            "Weekly values from execution day to execution day. Dashed: the same dollar in Treasury "
            "bills (cash). On a log scale, equal distances are equal returns. {bands}",
            bands=GREY_BANDS,
        ),
    )
    fall = figures.lines(
        saved.drawdown(c.results, c.period, c.methods),
        "value",
        c.p,
        title="below the last peak",
        label="Drawdown",
        fmt=".0%",
        height=220,
        **shared,
    )
    parts.figure(
        fall,
        f"drawdown_{c.period}",
        "Drawdown",
        "How far the value is below its highest past level; zero means a new peak. Same time axis as above.",
    )

    _years(c)
    _market_states(c)
    _distribution(c)


def _years(c: parts.Choice) -> None:
    data = saved.yearly(c.results, c.period, c.methods)
    fig = figures.heat(
        data,
        c.p,
        row="method",
        column="year",
        rows=[*c.methods, saved.CASH],
        columns=sorted(set(data.year)),
        label="Net return",
        fmt=".1%",
        diverging=True,
    )
    last = c.results.table("years").query("period == @c.period").last_day.max()
    note = (
        ""
        if (last.month, last.day) == (12, 31)
        else t(
            " {year} stops on {day} {en_month}.",
            year=last.year,
            month=last.month,
            day=last.day,
            en_month=f"{last:%B}",
        )
    )
    parts.figure(
        fig,
        f"years_{c.period}",
        "Net return by calendar year",
        t("Blue: gain. Red: loss. The last row is the return of Treasury bills.{note}", note=note),
    )


def _market_states(c: parts.Choice) -> None:
    st.subheader(t("Calm and stress weeks"))
    cells = st.columns(2, gap="large")
    for cell, stress in zip(cells, (False, True), strict=True):
        data = saved.by_market_state(c.results, c.period, c.methods, stress)
        weeks = int(data.weeks.iloc[0])
        fig = figures.dots(
            data, c.p, title="basis points per week", label="Mean weekly return over cash (bp)", fmt=".0f"
        )
        name = "stress" if stress else "calm"
        read = t(
            "Mean weekly return over cash with its 95% interval, over {weeks} {state} weeks. The two charts "
            "have different scales.",
            weeks=weeks,
            state=name,
        )
        if weeks < 30:
            read += t(" With {weeks} weeks this says almost nothing about the next stress.", weeks=weeks)
        with cell:
            parts.figure(fig, f"{name}_{c.period}", "Stress weeks" if stress else "Calm weeks", read)


def _distribution(c: parts.Choice) -> None:
    st.subheader(t("Weekly returns of one method"))
    method = parts.one_method("method")
    returns = saved.weekly_returns(c.results, c.period, method)
    var, tail = saved.sample_var(returns.to_numpy())
    cvar = float(saved.final_runs(c.results, c.period, [method]).cvar95.iloc[0])
    fig = figures.histogram(
        returns,
        method,
        c.p,
        title="net return of the week",
        label="Net weekly return",
        marks=[figures.Line(-var, "VaR 95%"), figures.Line(-cvar, "CVaR 95%")],
    )
    parts.figure(
        fig,
        f"weekly_returns_{method}_{c.period}",
        t("Distribution of the {weeks} weekly returns of {method}", weeks=len(returns), method=method),
        t(
            "VaR: 95% of the weeks lost no more than this. CVaR: the mean of the worst {tail} weeks. "
            "Both describe this sample; with so few weeks in the tail they do not measure the risk "
            "ahead.",
            tail=tail,
        ),
    )
