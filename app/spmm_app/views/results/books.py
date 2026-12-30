"""Books and attribution: where did the result come from?"""

from __future__ import annotations

import streamlit as st

from ...charts import figures, studies
from ...content.language import t
from ...services import books
from . import parts

GROSS = "Price gains before costs, each day as a share of the NAV, added up and divided by the years"


def render() -> None:
    st.title(t("Books and attribution"))
    st.markdown(t("What did each method hold, and which positions made or lost the money?"))
    c = parts.controls(highlight=False)
    _gains(c)
    st.divider()
    method = parts.one_method("method")
    _by_year(c, method)
    _positions(c, method)
    st.divider()
    _trees(c)


def _gains(c: parts.Choice) -> None:
    st.subheader(t("Gain by asset class and by trading rule"))
    for kind, title, read in (
        ("asset", "By asset class, per year", f"{GROSS}. Blue is a gain, red a loss."),
        (
            "sleeve",
            "By trading rule (sleeve), per year",
            "Each book is written as a mix of the five portfolios that the trading rules propose, in "
            "units of risk; what no mix explains is on its own line. Weekly returns, so the total differs "
            "a little from the table above.",
        ),
    ):
        data = books.gains(c.results, c.period, c.methods, kind)
        fig = figures.heat(
            data,
            c.p,
            row="part",
            column="method",
            rows=list(dict.fromkeys(data.part)),
            columns=list(c.methods),
            label="Gain per year",
            fmt=".1%",
            diverging=True,
        )
        parts.figure(fig, f"gain_by_{kind}_{c.period}", title, read)


def _by_year(c: parts.Choice, method: str) -> None:
    st.subheader(t("The book of {method}", method=method))
    kinds = [("asset", "Gain by asset class and year")]
    if c.period == "validation":
        kinds.append(("sleeve", "Gain by trading rule and year"))
    for kind, title in kinds:
        data = books.gains_by_year(c.results, c.period, method, kind)
        fig = figures.heat(
            data,
            c.p,
            row="part",
            column="year",
            rows=list(dict.fromkeys(data.part)),
            columns=sorted(set(data.year)),
            label="Gain in the year",
            fmt=".0%",
            diverging=True,
        )
        read = "Gains of the year before costs, as a share of the NAV. The last row is their sum."
        parts.figure(fig, f"{kind}_by_year_{method}_{c.period}", title, read)
    if c.period == "test":
        st.caption(
            t(
                "The split by trading rule exists per year for validation only: for the test, the study "
                "saved the totals, and the app never opens that period again."
            )
        )


def _positions(c: parts.Choice, method: str) -> None:
    fig = studies.areas(
        books.exposure(c.results, c.period, method),
        c.p,
        order=books.classes(c.results),
        title="multiples of the NAV",
        label="Long and short positions by asset class",
        window=c.window,
    )
    gross = books.largest_exposure(c.results, c.period)[method]
    parts.figure(
        fig,
        f"exposure_{method}_{c.period}",
        "Long and short positions",
        t(
            "Means over {block} weeks. Long positions above zero, short ones below, without risk "
            "weights; on average they add up to {gross:.1f} times the NAV. Treasury futures move "
            "little, so their positions are large; the leverage limit gives them a smaller weight.",
            block=books.BLOCK,
            gross=gross,
        ),
    )
    blocks = books.book_blocks(c.results, c.period, method)
    limit = min(1.0, max(0.1, round(float(blocks.value.abs().quantile(0.95)), 1)))
    fig = studies.book_map(
        blocks,
        c.p,
        rows=books.tickers(c.results),
        limit=limit,
        label="Position, share of NAV",
        window=c.window,
    )
    parts.figure(
        fig,
        f"book_{method}_{c.period}",
        "Every position over time",
        t(
            "Mean position over blocks of {block} weeks as a share of the NAV: blue is long, red is "
            "short. The colour is full from {limit:.0%} on. Sectors, countries, commodities, then "
            "futures (=F).",
            block=books.BLOCK,
            limit=limit,
        ),
    )
    held = books.instruments(c.results, c.period, method)
    fig = studies.ranked(held, c.p, title="gain over the period, share of NAV", label="Total gain")
    parts.figure(
        fig,
        f"instruments_{method}_{c.period}",
        "Gain by instrument",
        t(
            "Over the whole period, before costs, from the largest gain to the largest loss. {held} "
            "of the 30 instruments were held.",
            held=len(held),
        ),
    )


def _trees(c: parts.Choice) -> None:
    st.subheader(t("What the multistage model advises (SP-MS)"))
    cash = books.weeks_all_in_cash(c.results, c.period)
    seen = (
        t("In this period the tree advised to hold only cash in {cash:.0%} of the weeks.", cash=cash)
        if cash
        else t("In this period the tree always asked for some risk.")
    )
    st.markdown(
        t(
            "Every week SP-MS first solves a tree of possible futures over four weeks. Its first decision "
            "says how much wealth to put in each trading rule, and this becomes a cap on the leverage of "
            "the book. {seen}",
            seen=seen,
        )
    )
    fig = studies.curves(
        books.advice(c.results, c.period),
        c.p,
        x="date",
        order=("cap advised by the tree", "leverage of the book"),
        x_title=None,
        title="leverage",
        label="Leverage of SP-MS and the cap advised by its tree",
        axis_format=".0f",
        window=c.window,
        height=280,
    )
    parts.figure(
        fig,
        f"advice_{c.period}",
        "The cap and the book",
        "Risk-weighted leverage. Selling costs money, so the book can stay below its cap or come down later.",
    )
    fig = studies.areas(
        books.allocation(c.results, c.period),
        c.p,
        order=books.SLEEVES,
        title="multiples of the NAV",
        label="Wealth that the tree puts in each trading rule",
        window=c.window,
        height=260,
    )
    parts.figure(
        fig,
        f"allocation_{c.period}",
        "The first decision of each tree",
        "Wealth put in each trading rule, in multiples of the NAV. The rest is cash; above 1, it is "
        "borrowed.",
    )
