"""Backtest lab: the study's weekly backtest with the visitor's settings, as a job that can be paused."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime

import pandas as pd
import streamlit as st

from ... import runtime, wiring
from ...charts import figures, studies
from ...charts.palette import Palette, palette
from ...content import backtest_lab as said
from ...content import lab as shared
from ...content.methods import METHODS
from ...ports import Backtests, PortError, Results
from ...services import backtests, lab
from ...services import bench as benches
from ...services import job as jobs
from ...services import statistics as stat
from ...services.replay import SAME
from ...services.words import number, percent
from .. import frame, links, show
from . import controls

BENCH, GO = "backtest_bench", "backtest_go"
EXPLAINED = 0.002  # of a weekly return: a larger gap with the saved run is no matter of rounding
RETURN_AND_RISK = {
    "method": (None, "Method", ""),
    "settings": (None, "Settings", "Yours, or those of the study on the same weeks"),
    "gross": (".1%", "Before costs", "Net return plus the costs"),
    "costs": (".1%", "Costs", "Spread, fees, market impact, futures rolls and short-sale fee"),
    "return": (".1%", "Net return", "After all costs, interest on cash included"),
    "volatility": (".1%", "Volatility", "Standard deviation of the weekly returns, per year"),
    "sharpe": (".2f", "Sharpe", "Mean weekly return over cash divided by its standard deviation, per year"),
    "interval": (None, "95% interval", "Interval of the Sharpe ratio, robust to serial correlation"),
    "t": (".1f", "t", "The Sharpe ratio in units of its rule-of-thumb error"),
}
FALLS = {
    "method": (None, "Method", ""),
    "settings": (None, "Settings", ""),
    "max_drawdown": (".1%", "Largest fall", "From a past peak, week to week"),
    "fall": (None, "When", "From the peak to the lowest point"),
    "worst_week": (".1%", "Worst week", "Net return of that week"),
    "worst_end": (None, "It ended on", ""),
}
TRADING_AND_LIMITS = {
    "method": (None, "Method", ""),
    "settings": (None, "Settings", ""),
    "turnover": (".1f", "Turnover", "Sum of all trades, in multiples of the NAV"),
    "leverage": (".2f", "Leverage", "Mean risk-weighted leverage after trading"),
    "breach": (".0%", "Above a limit", "Share of the weeks that start with the book above a risk limit"),
    "empty": (".0%", "Weeks empty", "Share of the weeks without any position"),
}
LEDGER_NAMES = {
    "time": ("Time (UTC)", None),
    "event": ("Event", None),
    "trial": ("Setting", "Its number in this session; empty for the settings of the study"),
    "method": ("Method", None),
    "parameters": ("Changed", "What differs from the study"),
    "code": ("Code", "Version of the research code"),
    "window": ("Window", None),
    "tag": ("Tag", None),
    "weeks_done": ("Weeks done", None),
    "score": ("Score S", "The rule of the study: mean gain over cash against the CVaR"),
}


def render() -> None:
    results = wiring.results()
    st.title("Backtest lab")
    st.markdown(said.QUESTION)
    st.badge(shared.EXPLORATION, color="orange", icon=":material/science:")
    st.caption(said.CAREFUL)
    loop = _loop()
    if loop is None:
        return
    _examples()
    _form(results, loop)
    bench = _bench()
    if bench.job is None:
        st.info("Press **Run**, or one of the examples above.")
    else:
        st.divider()
        plan = bench.plan
        what = f"{plan.weeks} weeks from {plan.date}"
        with show.about(controls.about(what, plan.changes, plan.nav)):
            _show(results, bench)
    with show.about("backtests of one session of the lab, in-sample, not results of the study"):
        _ledger(bench)
    if bench.running:
        frame.after_the_paint(lambda: _keep(benches.work(_bench(), _desk(loop))))


def _bench() -> benches.Bench:
    return st.session_state.get(BENCH) or benches.Bench()


def _keep(bench: benches.Bench) -> None:
    """The plan, the job, the answer and the ledger change together, in one step."""
    st.session_state[BENCH] = bench


def _desk(loop: Backtests) -> benches.Desk:
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
    return benches.Desk(loop, wiring.results(), wiring.decisions().frozen().code_version, now)


# ------------------------------------------------------------------------------ the market history
def _loop() -> Backtests | None:
    """The weekly loop, or None after the page has said how to get one."""
    port = controls.engine()
    if not port.every_week():
        _ask_for_the_data()
        return None
    frame.announce("backtest_history", "Reading the market history…")
    return port.backtests()


def _ask_for_the_data() -> None:
    in_browser = runtime.current().in_browser
    st.markdown(said.NO_HISTORY if in_browser else said.NO_HISTORY_HERE)
    st.markdown(said.LOCALLY)
    st.code(said.COMMAND, language="bash")
    st.markdown(said.OWN_FILE)
    st.caption(said.STAYS_IN_BROWSER if in_browser else said.STAYS_ON_SERVER)
    file = st.file_uploader("panel.parquet", type="parquet", key="panel", max_upload_size=50)
    if file is not None:
        frame.announce(f"panel_{file.file_id}", "Reading your file and rebuilding the signals…")
        theirs = wiring.decisions_with(file.getvalue())
        try:
            theirs.backtests()
        except PortError as exc:
            st.error(f"This file cannot be used: {exc}.")
        else:
            controls.use(theirs)
            st.rerun()
    st.markdown(said.MEANWHILE)
    links.to("variants", "Saved variants")
    links.to("decision", "Decision lab: one week, with your settings")


# ------------------------------------------------------------------------------ what is asked
def _examples() -> None:
    st.markdown("**Examples.** One click fills the form and runs it.")
    with st.container(horizontal=True, gap="small"):
        for e in said.EXAMPLES:
            st.button(e.name, on_click=_fill, args=(e,), help=e.look, key=f"backtest_{e.name}")


def _fill(example: said.Example) -> None:
    """Every setting as in the study, then those of the example."""
    state = st.session_state
    state.update(controls.as_shown(lab.frozen_values(wiring.results()) | dict(example.settings)))
    state["run"] = list(example.methods)
    state["window"] = example.months
    state["size"] = next(iter(controls.SIZES))
    state[GO] = True


def _form(results: Results, loop: Backtests) -> None:
    weeks = loop.weeks()
    months = backtests.months(weeks)
    v = controls.as_shown(lab.frozen_values(results))
    in_browser = runtime.current().in_browser
    with st.form("backtest", border=True):
        a, b = st.columns([2, 1], gap="large")
        span = a.select_slider(
            "Months", months, (months[0], months[-1]), key="window", bind=show.BIND, help=said.WINDOW
        )
        size = b.selectbox(
            "Fund size at the start", controls.SIZES, key="size", bind=show.BIND, help=said.SIZE
        )
        methods = st.pills(
            "Methods",
            METHODS,
            selection_mode="multi",
            default=said.EXAMPLES[0].methods,
            key="run",
            bind=show.BIND,
            help=said.METHODS,
        )
        values = controls.settings(v)
        pressed = st.form_submit_button("Run", type="primary", icon=":material/play_arrow:")
    if in_browser and "CC" in methods:
        st.caption(said.FORM_B)
    if not (pressed or st.session_state.pop(GO, False)):
        return
    if not methods:
        st.warning("Choose at least one method.")
        return
    plan = backtests.plan(results, weeks, span, methods, controls.SIZES[size], values, in_browser)
    expected = jobs.remaining(jobs.begin(plan.requests, _bench().known), in_browser)
    if in_browser and expected > jobs.LONGEST_IN_BROWSER:
        st.warning(
            f"This would take about {_time(expected)} in a browser, more than the "
            f"{_time(jobs.LONGEST_IN_BROWSER)} that this page allows. Choose fewer methods or weeks, or run "
            "the app on your machine."
        )
        return
    _keep(benches.start(_bench(), plan, _desk(loop)))


# ------------------------------------------------------------------------------ the job
def _pause() -> None:
    _keep(benches.pause(_bench()))


def _resume() -> None:
    _keep(benches.resume(_bench()))


def _cancel() -> None:
    _keep(benches.cancel(_bench(), _desk(controls.engine().backtests())))


def _time(seconds: float) -> str:
    if seconds < 90:
        return f"{max(1, round(seconds))} s"
    return f"{round(seconds / 60)} minutes"


# ------------------------------------------------------------------------------ what is shown
def _show(results: Results, bench: benches.Bench) -> None:
    plan, job = bench.plan, bench.job
    first = pd.Timestamp(plan.date)
    size = controls.size_name(plan.nav) if plan.nav else "$100M"
    st.subheader(f"{plan.weeks} weeks from {first.day} {first:%B %Y}", anchor="answer")
    st.markdown(
        f"The fund starts with \\{size} in cash. {controls.changed(results, plan.changes, plan.unused)}"
    )
    if plan.form_b and "CC" in plan.methods:
        st.caption(said.FORM_B)
    p = palette(show.dark())
    if job.status == jobs.DONE:
        _answer(results, plan, bench.outcomes, p)
        return
    _progress(job)
    mine = [job.run(plan.request(m)) for m in plan.methods]
    if all(r.done for r in mine):
        show.figure(
            figures.lines(
                backtests.so_far(mine), "value", p, title="value of one dollar", label="Wealth so far"
            ),
            "backtest_so_far",
            "So far",
            "One dollar with your settings, at the end of each week that is done. The measures come at the "
            "end: a run that is stopped early gives none.",
        )


def _progress(job: jobs.Job) -> None:
    done = f"{job.done} of {job.weeks} weekly decisions"
    if job.status == jobs.FAILED:
        st.error(f"The backtest stopped after {done}. {job.fault}.")
        return
    if job.status == jobs.CANCELLED:
        st.info(f"Cancelled after {done}. The run keeps its lines in the ledger.")
        return
    left = _time(jobs.remaining(job, runtime.current().in_browser))
    paused = job.status == jobs.PAUSED
    st.progress(job.done / job.weeks, text=f"{done}, about {left} left" + (" (paused)" if paused else ""))
    with st.container(horizontal=True, gap="small"):
        if paused:
            st.button("Resume", on_click=_resume, icon=":material/play_arrow:")
        else:
            st.button("Pause", on_click=_pause, icon=":material/pause:")
        st.button("Cancel", on_click=_cancel, icon=":material/stop:")


def _answer(
    results: Results, plan: backtests.Plan, outcomes: Sequence[backtests.Outcome], p: Palette
) -> None:
    weeks = backtests.complete_weeks(outcomes[0].study)
    _check(results, plan, outcomes)
    short = weeks <= backtests.ONE_YEAR
    if short:
        st.badge("Mechanics only", color="gray", icon=":material/build:")
        st.markdown(
            f"In {weeks} complete weeks only a true Sharpe ratio near "
            f"**{number(stat.smallest_detectable_sharpe(weeks), 1)}** is told from zero in four cases out of "
            "five, so none is shown. A window this short shows how a method trades, not how good it is."
        )
    table = backtests.summary(outcomes)
    if table.sharpe.isna().all():
        table = table.drop(columns=["sharpe", "interval", "t"])
    unit = "over the window" if short else "per year"
    st.markdown("##### Return and risk")
    st.caption(f"Returns and costs {unit}.")
    _table(table.drop(columns="volatility") if short else table, RETURN_AND_RISK, "backtest_return_and_risk")
    st.markdown("##### Falls")
    _table(table, FALLS, "backtest_falls")
    st.markdown("##### Trading and limits")
    st.caption(f"Turnover {unit}.")
    _table(table, TRADING_AND_LIMITS, "backtest_trading_and_limits")
    empty = [o.method for o in outcomes if any(backtests.always_empty(m) for m in o.shown.values())]
    if empty:
        st.info(
            f"{', '.join(empty)}: a book that is empty every week earns the interest on cash, and no ratio."
        )
    compared = [o for o in outcomes if o.luck is not None]
    for o in compared:
        st.markdown(_compared(o))
    if compared:
        st.caption(said.HOW_TO_READ)
    _over_time(outcomes, p)
    st.caption(said.HYPOTHETICAL)
    links.to("measures", "How each measure is computed")
    links.to("reliability", "How far a ranking can be trusted")


def _table(table: pd.DataFrame, columns: dict, key: str) -> None:
    kept = {c: spec for c, spec in columns.items() if c in table}
    formats = {c: fmt for c, (fmt, _, _) in kept.items() if fmt}
    names = {c: (title, meaning or None) for c, (_, title, meaning) in kept.items()}
    show.table(table[list(kept)], key, formats, names)


def _check(results: Results, plan: backtests.Plan, outcomes: Sequence[backtests.Outcome]) -> None:
    """The settings of the study from the first week on must give the run that the study saved."""
    gaps = {
        o.method: backtests.gap_to_the_saved_run(results, plan.reference(o.method), o.study) for o in outcomes
    }
    gaps = {m: gap for m, gap in gaps.items() if gap is not None}
    if not gaps:
        return
    apart = [m for m, gap in gaps.items() if gap > SAME]
    if not apart:
        st.success(
            f"With the settings of the study, {', '.join(gaps)} give{'s' if len(gaps) == 1 else ''} the run "
            "that the study saved, week by week.",
            icon=":material/check:",
        )
        return
    largest = max(gaps[m] for m in apart)
    told = (
        f"With the settings of the study, {', '.join(apart)} give{'s' if len(apart) == 1 else ''} weekly "
        "returns that differ from the saved run"
    )
    if largest <= EXPLAINED:
        st.warning(
            f"{told} by up to {percent(largest, 3)}. Prices downloaded on another day, or another processor "
            "for CC, can explain so little."
        )
    else:
        by = f" by up to {percent(largest, 1)}" if largest < 1 else ""
        st.error(f"{told}{by}. That is no matter of rounding: do not trust the lab with these data.")


def _compared(o: backtests.Outcome) -> str:
    """The two ratios, their difference, and how many settings were tried to get there."""
    yours, study, luck = backtests.ratio(o.yours), backtests.ratio(o.study), o.luck
    if pd.isna(o.p):
        first = "The same weekly returns as with the settings of the study"
    else:
        first = (
            f"A Sharpe ratio of {number(yours.sharpe, 2)} against {number(study.sharpe, 2)} with the "
            f"settings of the study: a difference of {number(o.difference, 2, sign=True)}, p-value "
            f"{number(o.p, 2)}"
        )
    if luck.excluded:
        verdict = "For settings so alike, that is more than luck alone would give"
    elif yours.sharpe > 0:
        verdict = "Luck is not excluded"
    else:
        verdict = "There is no gain over cash to explain"
    return (
        f"**{o.method}.** {first}. This is setting {luck.trial} of {luck.here} in this session, after "
        f"{luck.study} backtests of the study: on a window of this length, the highest of {luck.tried} "
        f"settings without any skill would reach a ratio of about {number(luck.by_luck, 2)} if they are as "
        f"alike as those of the study, and {number(luck.if_unrelated, 2)} if they have nothing in common. "
        f"Deflated Sharpe ratio: {number(luck.deflated, 2)}. {verdict}."
    )


def _over_time(outcomes: Sequence[backtests.Outcome], p: Palette) -> None:
    st.markdown("##### Week by week")
    options = [o.method for o in outcomes]
    if st.session_state.get("of_run") not in options:
        st.session_state.pop("of_run", None)
    with st.container(horizontal=True, gap="medium"):
        code = st.segmented_control("Method", options, default=options[0], required=True, key="of_run")
        look = st.segmented_control("Show", list(said.LOOKS), default="Wealth", required=True, key="run_look")
    what, title, read = said.LOOKS[look]
    outcome = next(o for o in outcomes if o.method == code)
    data, order = backtests.over_time(outcome, what)
    own, wide = p.methods[METHODS.index(code)], data.value.max() - data.value.min()
    colours = {
        backtests.YOURS: own,
        backtests.STUDYS: own if outcome.yours is None else p.ink,
        backtests.CASH: p.cash,
    }
    fig = studies.curves(
        data,
        p,
        x="date",
        order=order,
        x_title=None,
        title=title,
        label=f"{look} of {code}",
        fmt=".1%" if what == "drawdown" else ".2f",
        axis_format=".0%" if what == "drawdown" else ".2f" if wide < 0.5 else ".1f",
        y_domain=controls.around(data.value) if what == "wealth" and wide >= 0.5 else None,
        colours=[colours[name] for name in order],
    )
    show.figure(fig, f"backtest_{what}", f"{look} of {code}", read)


def _ledger(bench: benches.Bench) -> None:
    ledger = bench.ledger
    if not ledger.lines:
        return
    counted = f"settings tried: {len(ledger.tried)}, windows looked at: {len(ledger.windows)}"
    with st.expander(f"Ledger of this session ({counted})"):
        st.caption(said.LEDGER)
        show.table(ledger.table(), "session_ledger", {"score": ".6f"}, LEDGER_NAMES)
