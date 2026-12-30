"""Reliability: how much of the ranking is luck?"""

from __future__ import annotations

import streamlit as st

from ...charts import studies
from ...content.methods import METHODS, PERIOD_NAMES
from ...services import reliability as rel
from ...services import results as saved
from . import parts


def render() -> None:
    st.title("Reliability")
    st.markdown("How much of the ranking is luck? Four checks, from the simplest to the strictest.")
    c = parts.controls(time_axis=False, highlight=False)
    _order(c)
    _pairs(c)
    _draws(c)
    _search(c)
    _limits(c)


def _order(c: parts.Choice) -> None:
    st.subheader("1. Did the order hold in new years?")
    first, second = (rel.ranks(c.results, p) for p in rel.PERIODS)
    moved = sum(int(first[m] != second[m]) for m in METHODS)
    st.markdown(
        f"The settings were chosen on 2013–2019, then frozen and used on 2020–2026. {moved} of the "
        f"{len(METHODS)} methods changed rank. The first of the test, {second.idxmin()}, was number "
        f"{first[second.idxmin()]} in validation; the first of validation, {first.idxmin()}, was number "
        f"{second[first.idxmin()]} in the test."
    )
    fig = studies.spread(
        rel.change_of_order(c.results, c.methods),
        c.p,
        kinds=tuple(rel.PERIODS.values()),
        title="Sharpe ratio per year",
        label="Sharpe ratio",
    )
    parts.figure(
        fig,
        "order",
        "Sharpe ratio in the two periods",
        "The Sharpe ratio removes the return of cash, which was higher in the test. The intervals are on "
        "the Scoreboard page.",
    )
    st.markdown(f"##### {PERIOD_NAMES[c.period]}: each ratio with its error")
    names = {
        "method": ("Method", ""),
        "sharpe": ("Sharpe", "Per year, over cash"),
        "se": ("Error", "Standard error, robust to serial correlation"),
        "low": ("From", "95% interval"),
        "high": ("To", "95% interval"),
        "t": ("t-value", "Ratio times the square root of the years; beyond ±2 is unusual under luck"),
        "skewness": ("Skewness", "Below zero: the bad weeks are larger than the good ones"),
        "kurtosis": ("Kurtosis", "3 for a normal law; above it, extreme weeks are more frequent"),
        "above_luck": (
            "Above luck",
            "Confidence that the true ratio is above the highest one that the study's search would find "
            "by luck: 1 minus the p-value",
        ),
    }
    table = rel.estimates(c.results, c.period, c.methods)
    formats = {k: ".2f" for k in table.columns if k not in ("method", "above_luck")} | {"above_luck": ".0%"}
    shown = {k: v for k, v in formats.items() if k in table}
    parts.table(table, f"estimates_{c.period}", shown, {k: v for k, v in names.items() if k in table})


def _pairs(c: parts.Choice) -> None:
    st.subheader("2. Is one method better than another?")
    every = rel.pairs(c.results, c.period)
    smallest, count = every.iloc[0], len(every)
    small = int((every.p < 0.05).sum())
    after = int((every.p_corrected < 0.05).sum())
    st.markdown(
        f"Seven methods make {count} pairs. In this period {small or 'none'} of the {count} differences "
        f"{'have' if small != 1 else 'has'} a p-value below 0.05; the smallest is {smallest.p:.3f} "
        f"({smallest.row}). But with {count} comparisons and no true difference at all, at least one such "
        f"value would appear with a probability of about {rel.luck(c.results)['false_alarm']:.0%} if they "
        f"were independent. After the correction for {count} pairs the smallest p-value is "
        f"{smallest.p_corrected:.2f}, and {after or 'no'} difference{'s are' if after > 1 else ' is'} "
        "significant."
    )
    if len(c.methods) < 2:
        st.info("Choose at least two methods to compare them.")
        return
    data = rel.pairs(c.results, c.period, c.methods)
    fig = studies.intervals(
        data,
        c.p,
        kinds=(rel.HOLDS, rel.AWAY),
        title="difference of Sharpe ratios",
        label="Difference",
    )
    parts.figure(
        fig,
        f"pairs_{c.period}",
        "Differences of Sharpe ratios with their 95% intervals",
        "Each pair is written as better − worse; the smallest p-value comes first. The table has the "
        f"p-values before and after the correction (times {count}, at most 1).",
    )


def _draws(c: parts.Choice) -> None:
    st.subheader("3. Would other random numbers give the same result?")
    r = rel.draw_ranges(c.results)
    text = lambda m: parts.minus(f"{r.low[m]:.2f} to {r.high[m]:.2f}")
    st.markdown(
        "Five methods use random samples or random trees. Their validation backtests were repeated with "
        "four other draws (never the test). For B2, SP and CC little changes: the Sharpe ratio stays "
        f"within {text('B2')}, {text('SP')} and {text('CC')}. For the other two the draw can decide the "
        f"result: {text('SP-CVaR')} for SP-CVaR, which rarely opens a book, and {text('SP-MS')} for SP-MS, "
        "which follows random trees."
    )
    data = rel.draws(c.results, c.methods)
    if data.empty:
        st.info("B1 and B3 use no random numbers. Choose another method to see its draws.")
        return
    fig = studies.spread(
        data, c.p, kinds=rel.DRAWS, title="Sharpe ratio per year, validation", label="Sharpe ratio"
    )
    parts.figure(
        fig,
        "draws",
        "Five draws of the random numbers (validation)",
        "Validation, whatever the period chosen above: other draws were never tried on the test years.",
    )


def _search(c: parts.Choice) -> None:
    st.subheader("4. What would a search find by luck alone?")
    f = rel.luck(c.results)
    cells = st.columns(4)
    cells[0].metric(
        "Backtests in the log",
        f["logged"],
        border=True,
        help="Every validation backtest, short ones included.",
    )
    cells[1].metric(
        "Counted as trials",
        f["trials"],
        border=True,
        help="Full validation backtests, repeats with other draws included.",
    )
    cells[2].metric(
        "Highest ratio by luck",
        f"{f['by_luck']:.2f}",
        border=True,
        help="Expected highest Sharpe ratio of that many settings without skill.",
    )
    cells[3].metric(
        f"Highest ratio found ({f['best_method']})",
        f"{f['best']:.2f}",
        border=True,
        help="Validation, final settings.",
    )
    st.markdown(
        "Whoever tries many settings and keeps the highest result will see a good one even without any "
        f"skill. For {f['trials']} trials that differ as much as those of this study, the highest would be "
        f"expected to show a Sharpe ratio of {f['by_luck']:.2f}. The highest validation ratio "
        f"of the seven methods is {f['best']:.2f}, {'below' if f['best'] < f['by_luck'] else 'above'} it. "
        f"The spread between trials is measured on the "
        f"{f['settings_with_a_book']} settings that hold a book."
    )


def _limits(c: parts.Choice) -> None:
    st.subheader("What these data cannot show")
    stress = saved.period_facts(c.results, "validation")["stress_decisions"]
    weeks = saved.period_facts(c.results, "validation")["decisions"]
    facts = {
        "One history": "The two periods are one path of the markets; only "
        f"{stress} of the {weeks} validation weeks are stress weeks.",
        "Instruments chosen in 2026": "Funds that disappeared before are missing, which can flatter.",
        "Constant costs": "Spreads, margins and fund fees are constants set by hand, not quotes of the day, "
        "and the prices come from a free source.",
        "The forecast is taken as known": "Every method trusts the same weak forecast. Its error is small "
        "in one week and heavy over years, and no model here plans for it.",
        "The test is spent": "Its years have been seen. A new idea would need new years for an honest test.",
    }
    st.markdown("\n".join(f"- **{name}.** {text}" for name, text in facts.items()))
