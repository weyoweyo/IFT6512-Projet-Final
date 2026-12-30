"""Saved variants: the full backtests that the study ran with other settings."""

from __future__ import annotations

import streamlit as st

from ... import wiring
from ...charts import studies
from ...charts.palette import Palette, palette
from ...content import lab as said
from ...content.language import listed, t
from ...services import variants
from .. import links, show
from . import controls

LOOKS = {  # name -> (column, title of the axis, how to read it)
    "Wealth": ("wealth", "value of one dollar", "One dollar at the start of 2013, after all costs."),
    "Leverage": ("leverage", "leverage", "Risk-weighted leverage of the new book. The limit is 4."),
}
FORMATS = {
    "return": ".1%",
    "volatility": ".1%",
    "sharpe": ".2f",
    "max_drawdown": ".0%",
    "cvar": ".1%",
    "turnover": ".0f",
    "breach": ".0%",
    "empty": ".0%",
}
NAMES = {  # in the order of the table
    "setting": ("Setting", None),
    "used": ("In the study", "The setting that was frozen before the test"),
    "return": ("Return", "Net return per year"),
    "volatility": ("Volatility", "Per year"),
    "sharpe": ("Sharpe", "Not defined for a book that is empty every week"),
    "max_drawdown": ("Largest fall", "Largest fall from a peak"),
    "cvar": ("Weekly CVaR", "Mean loss in the worst 5% of the weeks"),
    "turnover": ("Turnover", "Multiples of NAV per year"),
    "breach": ("Above a limit", "Share of the weeks that start above a risk limit"),
    "empty": ("Weeks empty", "Share of the weeks without any position"),
    "enough": ("Enough risk", "At least half the weekly risk of B1, so that holding cash cannot win"),
    "score": ("Score S", "Mean gain over cash against the CVaR; see the page Backtest and settings"),
}


def render() -> None:
    results = wiring.results()
    st.title(t("Saved variants"))
    st.markdown(t(said.VARIANTS))
    st.badge(t(said.EXPLORATION), color="orange", icon=":material/science:")
    st.caption(t(said.VARIANTS_CAREFUL))
    families = list(variants.FAMILIES)
    name = st.segmented_control(
        t("Setting"),
        families,
        default=families[0],
        format_func=t,
        required=True,
        **show.linked("setting"),
    )
    st.markdown(t(said.VARIANT_TEXTS[name]))
    table = variants.runs(results, name)
    look = st.segmented_control(
        t("Show"),
        list(LOOKS),
        default="Wealth",
        format_func=t,
        required=True,
        **show.linked("look"),
    )
    _over_time(results, name, look, palette(show.dark()))

    st.subheader(t("The measures"))
    shown = table.assign(
        enough=table.enough.map({True: "yes", False: "no"}),
        score=[variants.scored(s) for s in table.score],
        used=table.used.map({True: "✓", False: ""}),
    )[list(NAMES)]
    show.table(shown, f"variants_{families.index(name) + 1}", FORMATS, NAMES)
    if variants.FAMILIES[name].chooses:
        st.markdown(_why(name, table))
    links.to("backtest", "How settings were chosen")
    links.to("reliability", "How far a ranking can be trusted")
    links.to("decision", "Change the setting for one week")


def _over_time(results, name: str, look: str, p: Palette) -> None:
    column, title, read = LOOKS[look]
    data, order = variants.over_time(results, name, column)
    settings = [s for s in order if s != variants.CASH]
    colours = p.steps if len(settings) == 5 else p.steps[::2]
    fig = studies.curves(
        data,
        p,
        x="date",
        order=order,
        x_title=None,
        title=title,
        label=look,
        axis_format=".1f",
        y_domain=controls.around(data.value) if column == "wealth" else None,
        colours=[*colours, *([p.cash] if variants.CASH in order else [])],
    )
    still = list(variants.runs(results, name).query("empty == 1").setting)
    if still:
        lies = "that of cash" if column == "wealth" else "zero"
        read = t(read) + t(
            " The lines of {settings} lie on {line}: these books are always empty.",
            settings=listed(still, " and "),
            line=lies,
        )
    show.figure(fig, f"variants_{column}", look, read)


def _why(name: str, table) -> str:
    """The two steps of the rule, with the numbers of this family."""
    ruled_out = list(table[table.candidate & ~table.enough].setting)
    first = (
        t("{settings} took too little risk and dropped out. ", settings=listed(ruled_out))
        if ruled_out
        else ""
    )
    outside = list(table[~table.candidate].setting)
    second = (
        t("{settings} is the method SP and was not a candidate. ", settings=listed(outside))
        if outside
        else ""
    )
    among = "Of the settings that were left it" if ruled_out or outside else "It"
    return t(
        "**Why {chosen}.** {second}{first}{among} has the highest score S. With so few runs and "
        "such small differences, part of a highest score is luck.",
        chosen=variants.chosen(table),
        second=second,
        first=first,
        among=among,
    )
