"""Reliability: how much of the ranking is luck?"""

from __future__ import annotations

import streamlit as st

from ...charts import studies
from ...content.language import t
from ...content.methods import METHODS, PERIOD_NAMES
from ...services import reliability as rel
from ...services import results as saved
from . import parts


def render() -> None:
    st.title(t("Reliability"))
    st.markdown(t("How much of the ranking is luck? Four checks, from the simplest to the strictest."))
    c = parts.controls(time_axis=False, highlight=False)
    _order(c)
    _pairs(c)
    _draws(c)
    _search(c)
    _limits(c)


def _order(c: parts.Choice) -> None:
    st.subheader(t("1. Did the order hold in new years?"))
    first, second = (rel.ranks(c.results, p) for p in rel.PERIODS)
    moved = sum(int(first[m] != second[m]) for m in METHODS)
    st.markdown(
        t(
            "The settings were chosen on 2013–2019, then frozen and used on 2020–2026. {moved} of "
            "the {methods} methods changed rank. The first of the test, {first_of_test}, was number "
            "{its_validation} in validation; the first of validation, {first_of_validation}, was number "
            "{its_test} in the test.",
            moved=moved,
            methods=len(METHODS),
            first_of_test=second.idxmin(),
            its_validation=first[second.idxmin()],
            first_of_validation=first.idxmin(),
            its_test=second[first.idxmin()],
        )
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
    st.markdown(t("##### {period}: each ratio with its error", period=PERIOD_NAMES[c.period]))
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
    st.subheader(t("2. Is one method better than another?"))
    every = rel.pairs(c.results, c.period)
    smallest, count = every.iloc[0], len(every)
    small = int((every.p < 0.05).sum())
    after = int((every.p_corrected < 0.05).sum())
    st.markdown(
        t(
            "Seven methods make {count} pairs. In this period {en_small} of the {count} differences "
            "{en_have} a p-value below 0.05; the smallest is {p:.3f} ({pair}). But with {count} "
            "comparisons and no true difference at all, at least one such value would appear with a "
            "probability of about {false_alarm:.0%} if they were independent. After the correction "
            "for {count} pairs the smallest p-value is {p_corrected:.2f}, and {en_after} significant.",
            count=count,
            small=small,
            en_small=small or "none",
            en_have="have" if small != 1 else "has",
            p=smallest.p,
            pair=smallest.row,
            false_alarm=rel.luck(c.results)["false_alarm"],
            p_corrected=smallest.p_corrected,
            after=after,
            en_after=f"{after or 'no'} difference{'s are' if after > 1 else ' is'}",
        )
    )
    if len(c.methods) < 2:
        st.info(t("Choose at least two methods to compare them."))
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
        t(
            "Each pair is written as better − worse; the smallest p-value comes first. The table has "
            "the p-values before and after the correction (times {count}, at most 1).",
            count=count,
        ),
    )


def _draws(c: parts.Choice) -> None:
    st.subheader(t("3. Would other random numbers give the same result?"))
    r = rel.draw_ranges(c.results)
    text = lambda m: parts.minus(t("{low:.2f} to {high:.2f}", low=r.low[m], high=r.high[m]))
    st.markdown(
        t(
            "Five methods use random samples or random trees. Their validation backtests were "
            "repeated with four other draws (never the test). For B2, SP and CC little changes: the "
            "Sharpe ratio stays within {b2}, {sp} and {cc}. For the other two the draw can decide the "
            "result: {sp_cvar} for SP-CVaR, which rarely opens a book, and {sp_ms} for SP-MS, which "
            "follows random trees.",
            b2=text("B2"),
            sp=text("SP"),
            cc=text("CC"),
            sp_cvar=text("SP-CVaR"),
            sp_ms=text("SP-MS"),
        )
    )
    data = rel.draws(c.results, c.methods)
    if data.empty:
        st.info(t("B1 and B3 use no random numbers. Choose another method to see its draws."))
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
    st.subheader(t("4. What would a search find by luck alone?"))
    f = rel.luck(c.results)
    cells = st.columns(4)
    cells[0].metric(
        t("Backtests in the log"),
        f["logged"],
        border=True,
        help=t("Every validation backtest, short ones included."),
    )
    cells[1].metric(
        t("Counted as trials"),
        f["trials"],
        border=True,
        help=t("Full validation backtests, repeats with other draws included."),
    )
    cells[2].metric(
        t("Highest ratio by luck"),
        f"{f['by_luck']:.2f}",
        border=True,
        help=t("Expected highest Sharpe ratio of that many settings without skill."),
    )
    cells[3].metric(
        t("Highest ratio found ({method})", method=f["best_method"]),
        f"{f['best']:.2f}",
        border=True,
        help=t("Validation, final settings."),
    )
    st.markdown(
        t(
            "Whoever tries many settings and keeps the highest result will see a good one even "
            "without any skill. For {trials} trials that differ as much as those of this study, the "
            "highest would be expected to show a Sharpe ratio of {by_luck:.2f}. The highest "
            "validation ratio of the seven methods is {highest:.2f}, {side} it. The spread between "
            "trials is measured on the {settings} settings that hold a book.",
            trials=f["trials"],
            by_luck=f["by_luck"],
            highest=f["best"],
            side="below" if f["best"] < f["by_luck"] else "above",
            settings=f["settings_with_a_book"],
        )
    )


def _limits(c: parts.Choice) -> None:
    st.subheader(t("What these data cannot show"))
    stress = saved.period_facts(c.results, "validation")["stress_decisions"]
    weeks = saved.period_facts(c.results, "validation")["decisions"]
    facts = {
        "One history": t(
            "The two periods are one path of the markets; only {stress} of the {weeks} validation "
            "weeks are stress weeks.",
            stress=stress,
            weeks=weeks,
        ),
        "Instruments chosen in 2026": "Funds that disappeared before are missing, which can flatter.",
        "Constant costs": "Spreads, margins and fund fees are constants set by hand, not quotes of the day, "
        "and the prices come from a free source.",
        "The forecast is taken as known": "Every method trusts the same weak forecast. Its error is small "
        "in one week and heavy over years, and no model here plans for it.",
        "The test is spent": "Its years have been seen. A new idea would need new years for an honest test.",
    }
    st.markdown("\n".join(t("- **{title}.** {text}", title=a, text=b) for a, b in facts.items()))
