"""Decision lab: one real week, solved where the app runs, with the visitor's settings."""

from __future__ import annotations

from collections.abc import Callable, Mapping

import pandas as pd
import streamlit as st

from ... import runtime, wiring
from ...charts import figures, lessons
from ...charts import lab as drawn
from ...charts.palette import Palette, palette
from ...content import lab as said
from ...content.language import clauses, day, known, listed, t
from ...content.methods import METHODS
from ...ports import CASH, STUDY, Information, PortError, Results
from ...services import decisions, lab
from ...services.replay import SAME
from ...services.words import number, percent, plain
from .. import frame, links, show
from . import controls

FIRST_WEEK = "2015-08-26"
STARTS = {"its own book in the study": STUDY, "cash": CASH}
KEPT = 80  # solved decisions that stay in the session
CHOICE, BOOKS, ANSWERS, GO, VIEW = "lab_choice", "lab_books", "lab_answers", "lab_go", "lab_view"
BP = "basis points of NAV"
SUMMARY = {
    "method": (None, "Method", ""),
    "leverage": (".2f", "Leverage", "Risk-weighted leverage of the new book"),
    "held": (".0f", "Positions", "Instruments held, of 30"),
    "traded": (".2f", "Traded", "Sum of all trades, in multiples of NAV"),
    "gain": (".1f", "Expected gain, bp", "For the week, with the forecast of the fund, before costs"),
    "cost": (".1f", "Cost, bp", "Trading costs and the week's short-sale fee, as the models see them"),
    "cvar": (".2%", "CVaR 95%", "Mean loss in the 5% largest losses of the scenarios"),
    "broken": (".0%", "Limits broken", "Share of the scenarios in which a limit breaks before any new trade"),
    "distance": (
        ".2f",
        "Away from the study",
        "Sum of the differences with the book that the frozen settings give, in multiples of NAV",
    ),
    "seconds": (".3f", "Seconds", "Time of the solve here"),
}


def render() -> None:
    results = wiring.results()
    st.title(t("Decision lab"))
    st.markdown(t(said.QUESTION))
    st.badge(t(said.EXPLORATION), color="orange", icon=":material/science:")
    st.caption(t(said.CAREFUL))
    _examples()
    _form(results)
    choice = st.session_state.get(CHOICE)
    if choice is None:
        st.info(t("Press **Solve**, or one of the examples above."))
        return
    waits = st.container()  # the message of a solve, above the books that are already there
    st.divider()
    _head(results, choice)
    solved, failed, missing = _answers(choice)
    for method, why in failed.items():
        st.error(t("{method}: {fault}", method=method, fault=why))
    if solved:
        with show.about(controls.about(f"week of {choice.date}", choice.changes, choice.nav)):
            _show(results, choice, solved)
    if missing:
        _solve(results, choice, missing, waits)


# ------------------------------------------------------------------------------ what is asked
def _examples() -> None:
    st.markdown(t("**Examples.** One click fills the form and solves it."))
    with st.container(horizontal=True, gap="small"):
        for e in said.EXAMPLES:
            st.button(t(e.name), on_click=_fill, args=(e,), help=t(e.look), key=f"example_{e.name}")


def _fill(example: said.Example) -> None:
    """Every setting as in the study, then those of the example. The week stays."""
    state = st.session_state
    values = lab.frozen_values(wiring.results()) | dict(example.settings)
    state.update(controls.as_shown(values))
    state["solve"] = list(example.methods)
    state["size"] = example.size or next(iter(controls.SIZES))
    state["start"] = example.start or next(iter(STARTS))
    state[VIEW] = example.view
    state[GO] = True


def _form(results: Results) -> None:
    port = controls.engine()
    every = port.every_week() and st.toggle(
        t("All 365 weeks of 2013–2019 (the market data are on this machine)"), **show.linked("every")
    )
    if every:
        weeks = lab.days(port.dates(), results)
    else:
        stored = decisions.dates(results)
        weeks = pd.DataFrame({"date": stored.date, "label": stored.date + " " + stored.kind, "stored": True})
    v = controls.as_shown(lab.frozen_values(results))
    with st.form("lab", border=True):
        a, b, c = st.columns(3)
        first = list(weeks.date).index(FIRST_WEEK)
        week = a.selectbox(
            t("Week"),
            weeks.label,
            index=first,
            format_func=known,
            **show.linked("week"),
            help=t(said.WEEK),
        )
        start = b.selectbox(
            t("Starting book"), STARTS, format_func=t, **show.linked("start"), help=t(said.START)
        )
        size = c.selectbox(
            t("Fund size"), controls.SIZES, format_func=known, **show.linked("size"), help=t(said.SIZE)
        )
        methods = st.pills(
            t("Methods"),
            METHODS,
            selection_mode="multi",
            default=said.EXAMPLES[0].methods,
            **show.linked("solve"),
            help=t(said.METHODS),
        )
        values = controls.settings(v)
        pressed = st.form_submit_button(t("Solve"), type="primary", icon=":material/play_arrow:")
    if not (pressed or st.session_state.pop(GO, False)):
        return
    if not methods:
        st.warning(t("Choose at least one method."))
        return
    chosen = weeks[weeks.label == week].iloc[0]
    begin = STARTS[start]
    if not chosen.stored:
        begin = CASH  # said above the answer
    st.session_state[CHOICE] = lab.choose(results, chosen.date, methods, begin, controls.SIZES[size], values)


# ------------------------------------------------------------------------------ the solves
def _key(choice: lab.Choice, method: str) -> str:
    return choice.request(method).key(controls.engine().frozen().code_version)


def _answers(choice: lab.Choice) -> tuple[dict[str, lab.Solved], dict[str, str], list[str]]:
    """What the session already holds for this choice: the solved methods, the failed ones, the others."""
    held = st.session_state.setdefault(ANSWERS, {})
    solved, failed, missing = {}, {}, []
    for m in choice.methods:
        answer = held.get((_key(choice, m), choice.n))
        if answer is None:
            missing.append(m)
        elif isinstance(answer, str):
            failed[m] = answer
        else:
            solved[m] = answer
    return solved, failed, missing


def _slow(choice: lab.Choice, method: str) -> bool:
    return method == "CC" and choice.changes.get("cc_form", "A") == "A"


def _solve(results: Results, choice: lab.Choice, missing: list[str], waits) -> None:
    """Solve what is missing: the fast methods together first, then CC alone. Ends with a new run."""
    fast = [m for m in missing if not _slow(choice, m)]
    batch = fast or missing
    with waits:
        frame.announce(f"lab_{'_'.join(_key(choice, m) for m in batch)}_{choice.n}", _message(batch, fast))
    books, held = st.session_state.setdefault(BOOKS, {}), st.session_state[ANSWERS]
    for m in batch:
        key = _key(choice, m)
        try:
            if key not in books:
                books[key] = controls.engine().decide(choice.request(m))
            judged = controls.engine().judge(books[key], choice.n)
            held[key, choice.n] = lab.Solved(books[key], judged, _study_book(results, choice, m))
        except PortError as exc:
            held[key, choice.n] = str(exc)
    for memory in (books, held):
        while len(memory) > KEPT:
            del memory[next(iter(memory))]
    st.rerun()


def _message(batch: list[str], fast: list[str]) -> str:
    if fast:
        first = "" if st.session_state.get(BOOKS) else " The first time, the solvers are loaded too."
        return t("Solving {methods}…{first}", methods=listed(batch), first=first)
    if runtime.current().in_browser:
        return (
            "Solving CC with Form A, an integer program: 10 to 60 seconds in a browser. The page does not "
            "answer meanwhile. Form B, under *Models*, is immediate."
        )
    return "Solving CC with Form A, an integer program: this can take some seconds."


def _study_book(results: Results, choice: lab.Choice, method: str):
    stored = choice.date in set(decisions.dates(results).date)
    if not stored:
        return None
    return lab.study_book(controls.engine().saved(choice.date, method), choice.start)


# ------------------------------------------------------------------------------ the answer
def _head(results: Results, choice: lab.Choice) -> None:
    """The week, the start, and every setting that differs from the study."""
    start = t("Each method starts from its own book in the study" if choice.start == STUDY else "Start: cash")
    if choice.date not in set(decisions.dates(results).date):
        start += t(", because the study's own books are stored for its 24 dates only")
    size = "" if choice.nav is None else t("; the fund holds \\{size}", size=controls.size_name(choice.nav))
    changed = controls.changed(results, choice.changes, lab.unused(choice))
    st.subheader(day(pd.Timestamp(choice.date)), anchor="answer")
    st.markdown(t("{start}{size}. {changed}", start=start, size=size, changed=changed))


def _show(results: Results, choice: lab.Choice, solved: dict[str, lab.Solved]) -> None:
    _check(choice, solved)
    table = lab.summary(solved)
    if table.distance.isna().all():
        table = table.drop(columns="distance")
    formats = {c: fmt for c, (fmt, _, _) in SUMMARY.items() if fmt and c in table}
    names = {c: (title, meaning or None) for c, (_, title, meaning) in SUMMARY.items() if c in table}
    show.table(table, "lab_summary", formats, names)
    empty = [m for m, s in solved.items() if (abs(s.decision.book) < decisions.SMALL).all()]
    if empty:
        st.info(
            t(
                "{methods} {en_hold} nothing this week: with these settings no position is worth its "
                "cost and its risk to the model.",
                methods=listed(empty),
                en_hold="holds" if len(empty) == 1 else "hold",
            )
        )
    if VIEW in st.session_state:  # asked by an example; the control itself is forgotten during a wait
        st.session_state["show"] = st.session_state.pop(VIEW)
    view = st.segmented_control(
        t("Show"),
        list(VIEWS),
        default="Books",
        format_func=t,
        required=True,
        **show.linked("show"),
    )
    st.caption(t(said.VIEWS[view]))
    VIEWS[view](results, choice, solved, palette(show.dark()))
    links.to("methods", "How each method works")


def _check(choice: lab.Choice, solved: dict[str, lab.Solved]) -> None:
    """With the settings of the study, the books must be those of the study. Only CC may differ, and
    only when its book is as good: its search stops within a small distance of the optimum."""
    stored = {m: s for m, s in solved.items() if s.study is not None}
    if not choice.as_in_the_study or not stored:
        return
    gaps = {m: float(abs(s.decision.book - s.study).max()) for m, s in stored.items()}
    other, top = [m for m, gap in gaps.items() if gap > SAME], max(gaps.values())
    if not other:
        st.success(
            t(
                "These are the books that the study saved: no position differs by more than "
                "{gap:.0e} of NAV.",
                gap=top,
            )
            if top
            else t("These are the books that the study saved: no position differs."),
            icon=":material/check:",
        )
    elif other == ["CC"] and lab.as_good(solved["CC"]):
        st.info(
            t(
                "The book of CC differs a little from the saved one. Its search stops at any book within "
                "0.01 bp of the smallest cost, and another processor can stop at a neighbour."
            )
        )
    else:
        st.error(
            t(
                "The book of {methods} is not the one that the study saved: do not trust the lab.",
                methods=listed(other),
            )
        )


def _one(solved: Mapping[str, lab.Solved]) -> str:
    """The method of a view that shows a single one."""
    options = list(solved)
    if st.session_state.get("of") not in options:
        st.session_state.pop("of", None)
    code = st.segmented_control(t("Method"), options, default=options[-1], required=True, key="of")
    show.name(code)
    return code


def _books(results: Results, choice: lab.Choice, solved: dict[str, lab.Solved], p: Palette) -> None:
    data = lab.books(solved, results)
    if data.empty:
        st.info(t("No method holds a position."))
        return
    fig = figures.heat(
        data,
        p,
        row="instrument",
        column="method",
        rows=list(dict.fromkeys(data.instrument)),
        columns=list(solved),
        label="Position, multiples of NAV",
        fmt="+.2f",
        diverging=True,
        limit=1.0,  # the short Treasury futures reach six times the NAV and would hide all the others
    )
    show.figure(
        fig,
        "lab_books",
        "The new books, in multiples of NAV",
        "Blue: long. Red: short; the colour is full from 1. An empty cell: nothing, or less than 0.5% of "
        "NAV. Sectors, countries, commodities, index futures, then Treasury futures.",
    )


def _limits(results: Results, choice: lab.Choice, solved: dict[str, lab.Solved], p: Palette) -> None:
    data = lab.limits(solved, results)
    if data.empty:
        st.info(t("No method holds a position, so no limit is used."))
        return
    fig = figures.heat(
        data,
        p,
        row="limit",
        column="method",
        rows=list(dict.fromkeys(data.limit)),
        columns=list(solved),
        label="Share of the limit used",
        fmt=".0%",
        diverging=False,
        limit=1.0,
    )
    show.figure(
        fig,
        "lab_limits",
        "Share of each limit that the new books use",
        "100% is the limit. Limits that no book uses are left out.",
    )
    rows = [(m, *lab.at_a_cap(s)) for m, s in solved.items()]
    counts = clauses(
        t("**{method}** {trades} trades and {positions} positions", method=m, trades=a, positions=b)
        for m, a, b in rows
    )
    st.markdown(
        t(
            "Each instrument also has a largest trade and a largest position. At that limit: {counts}.",
            counts=counts,
        )
    )


def _trades(results: Results, choice: lab.Choice, solved: dict[str, lab.Solved], p: Palette) -> None:
    code = _one(solved)
    data = lab.trades(solved[code], results)
    if data.empty:
        st.info(t("{code} held nothing and trades nothing.", code=code))
        return
    show.figure(
        lessons.book(data[["ticker", "class", "before", "after", "trade"]], code, p),
        "lab_trades",
        "From the starting book to the new one",
        "Diamond: the position held. Dot: the position chosen. The line between them is the trade.",
    )
    st.markdown(t("##### The orders"))
    show.table(
        data.sort_values("of_cap", ascending=False, kind="stable"),
        "lab_orders",
        {
            "before": ".3f",
            "after": ".3f",
            "trade": ".3f",
            "millions": ".2f",
            "of_cap": ".0%",
            "cost": ".2f",
        },
        {
            "ticker": ("Instrument", None),
            "class": ("Class", None),
            "before": ("Before", "Multiples of NAV"),
            "after": ("After", "Multiples of NAV"),
            "trade": ("Trade", "Multiples of NAV"),
            "millions": ("Trade, $M", None),
            "of_cap": ("Of the largest trade", "Share of the largest trade that the market can absorb"),
            "cost": ("Cost, bp", BP),
        },
    )


def _scenarios(results: Results, choice: lab.Choice, solved: dict[str, lab.Solved], p: Palette) -> None:
    beta = float(choice.changes.get("beta", lab.frozen_values(results)["beta"]))
    level = percent(beta, 0)
    tails = lab.tails(solved, beta)
    show.figure(
        drawn.outcomes(lab.outcomes(solved), tails, p),
        "lab_outcomes",
        t("Next week in {count} scenarios", count=choice.n),
        t(
            "One stroke per scenario. The loss includes today's costs and the cheapest forced trades "
            "after a broken limit. The CVaR is the mean of the {tail} largest losses. Every book is "
            "judged with the forecast of the fund{sp_ms}.",
            tail=percent(1 - beta, 0),
            sp_ms=", SP-MS too, whose own model believes other sleeve weights" if "SP-MS" in solved else "",
        ),
    )
    code = _one(solved)
    s, row = solved[code], tails.set_index("method").loc[code]
    marks = [
        figures.Line(row["var"], t("VaR {level}:", level=level)),
        figures.Line(row["cvar"], t("CVaR {level}:", level=level)),
    ]
    if (abs(s.decision.book) < decisions.SMALL).all():
        st.info(t("{code} holds nothing: every scenario gives the same result.", code=code))
        return
    show.figure(
        lessons.scenario_losses(s.judged.loss, s.judged.broken, p, marks=marks),
        "lab_losses",
        t("The losses of {code}", code=code),
        t(
            "{broken} of {count} scenarios break a limit before any forced trade; in {stuck} a limit "
            "stays broken after the trades.",
            broken=int(s.judged.broken.sum()),
            count=choice.n,
            stuck=int(s.judged.stuck.sum()),
        ),
    )


def _model(results: Results, choice: lab.Choice, solved: dict[str, lab.Solved], p: Palette) -> None:
    code = _one(solved)
    s = solved[code]
    advice = lab.advice(s)
    if advice is not None:
        table, cap = advice
        st.markdown(t("##### The advice of the tree"))
        rows = [(r.sleeve, number(r.money, 2), number(r.weight, 2)) for r in table.itertuples()]
        show.words(("Sleeve", "Money, multiples of the NAV", "Weight in the forecast"), rows)
        st.markdown(
            t(
                "The leverage limit that follows from it is **{cap}**. {costs}",
                cap=number(cap, 2),
                costs=said.TREE_COSTS,
            )
        )
    show.figure(
        figures.steps(
            lab.worth(s), p, title="basis points of NAV", label="Value, bp", fmt="+,.2f", tip="+,.1f"
        ),
        "lab_worth",
        "What the decision is worth to the model",
        "Gains to the right, costs and the price of risk to the left, for one week."
        if code != "B1"
        else "B1 minimizes nothing: this is what its trades look like with the forecast of the fund.",
    )
    st.markdown(t("##### What the solver reports"))
    show.words(("What", "Value"), lab.reported(s))


def _information(results: Results, choice: lab.Choice, solved: dict[str, lab.Solved], p: Palette) -> None:
    request = choice.information()
    key = "lab_information_" + request.key(controls.engine().frozen().code_version)
    state = st.session_state
    st.markdown(
        t(
            "Three books for the same scenarios. **B2** plans for their average, **SP** for all of them, "
            "and the third is chosen as if the scenario of next week were already known. SP is the "
            "reference, from {start}.",
            start="the book that SP held in the study" if choice.start == STUDY else "cash",
        )
    )
    if key not in state:
        if not st.button(
            t("Compute (about {count} small linear programs)", count=choice.n), key="lab_information"
        ):
            return
        state[key] = "asked"
    if state[key] == "asked":
        frame.announce(
            f"{key}_shown", t("Solving one linear program for each of {count} scenarios…", count=choice.n)
        )
        try:
            state[key] = controls.engine().information(request)
        except PortError as exc:
            for name in (key, f"{key}_shown"):
                state.pop(name, None)  # or every later run of the page would fail in the same way
            st.error(t("The value of information cannot be computed: {fault}.", fault=str(exc)))
            st.button(t("Try again"), on_click=state.update, args=({key: "asked"},))
            return
    _worth_knowing(state[key])


def _worth_knowing(i: Information) -> None:
    with st.container(horizontal=True, gap="large"):
        st.metric(
            "VSS",
            f"{number(i.vss, 2)} bp",
            width="content",
            help=t("Value of the stochastic solution"),
        )
        if i.vss_lam is not None:
            st.metric(
                t("VSS with λ = {lam}", lam=plain(i.lam)),
                f"{number(i.vss_lam, 2)} bp",
                width="content",
                help=t("The same, when large losses have a price in the objective"),
            )
        st.metric(
            "EVPI",
            f"{number(i.evpi, 0)} bp",
            width="content",
            help=t("Expected value of perfect information"),
        )
    rows = (
        ("B2, the book of the average scenario (EEV)", i.eev),
        ("SP, one book for all scenarios (RP)", i.rp),
        ("One book per scenario, if the week were known (WS)", i.ws),
    )
    show.words(("Book", "Expected gain after costs, bp"), [(name, number(-value, 2)) for name, value in rows])
    same = (
        "are the same book"
        if i.distance < 1e-6
        else t("differ by {distance} of NAV in total", distance=number(i.distance, 2))
    )
    averse = (
        t(
            " With a price on large losses, the book of B2 is judged by the objective of SP-CVaR: it "
            "is {vss_lam} bp worse than the book of SP-CVaR, because an average hides the losses.",
            vss_lam=number(i.vss_lam, 2),
        )
        if i.vss_lam
        else ""
    )
    st.markdown(
        t(
            "**How to read it.** The VSS is the gain of SP over B2. This week the books of B2 and SP "
            "{same}.{averse} The EVPI is the gain of knowing the week over SP. It is large because "
            "nobody can choose the right side of thirty markets in advance: it measures the "
            "uncertainty, not something a better model could earn.",
            same=same,
            averse=averse,
        )
    )
    links.to("stochastic", "VSS and EVPI over all weeks", {"experiment": "Value of scenarios"})


VIEWS: dict[str, Callable] = {
    "Books": _books,
    "Limits": _limits,
    "Trades": _trades,
    "Scenarios": _scenarios,
    "Model": _model,
    "Value of information": _information,
}
