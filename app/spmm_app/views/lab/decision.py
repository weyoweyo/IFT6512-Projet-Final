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
from ...content.methods import METHODS, full_name
from ...ports import CASH, STUDY, Information, PortError, Results
from ...services import decisions, lab
from ...services.replay import SAME
from ...services.words import number, percent, plain
from .. import frame, links, show

FIRST_WEEK = "2015-08-26"
STARTS = {"its own book in the study": STUDY, "cash": CASH}
SIZES = {
    "as in the study": None,
    "$10M": 10e6,
    "$25M": 25e6,
    "$50M": 50e6,
    "$100M": 100e6,
    "$250M": 250e6,
    "$500M": 500e6,
    "$1bn": 1e9,
    "$2.5bn": 2.5e9,
    "$5bn": 5e9,
}
PER_CENT = ("beta", "eps", "trade_share")  # shown as percentages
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
    st.title("Decision lab")
    st.markdown(said.QUESTION)
    st.badge(said.EXPLORATION, color="orange", icon=":material/science:")
    st.caption(said.CAREFUL)
    _examples()
    _form(results)
    choice = st.session_state.get(CHOICE)
    if choice is None:
        st.info("Press **Solve**, or one of the examples above.")
        return
    waits = st.container()  # the message of a solve, above the books that are already there
    st.divider()
    _head(results, choice)
    solved, failed, missing = _answers(choice)
    for method, why in failed.items():
        st.error(f"{method}: {why}")
    if solved:
        _show(results, choice, solved)
    if missing:
        _solve(results, choice, missing, waits)


# ------------------------------------------------------------------------------ what is asked
def _examples() -> None:
    st.markdown("**Examples.** One click fills the form and solves it.")
    with st.container(horizontal=True, gap="small"):
        for e in said.EXAMPLES:
            st.button(e.name, on_click=_fill, args=(e,), help=e.look, key=f"example_{e.name}")


def _fill(example: said.Example) -> None:
    """Every setting as in the study, then those of the example. The week stays."""
    state = st.session_state
    values = lab.frozen_values(wiring.results()) | dict(example.settings)
    state.update(_as_shown(values))
    state["solve"] = list(example.methods)
    state["size"] = example.size or next(iter(SIZES))
    state["start"] = example.start or next(iter(STARTS))
    state[VIEW] = example.view
    state[GO] = True


def _as_shown(values: Mapping[str, object]) -> dict[str, object]:
    """Settings as the controls hold them: per cent for shares, one control for each sleeve."""
    out = {k: round(100 * v, 4) if k in PER_CENT else v for k, v in values.items() if k != "sleeve_weights"}
    return out | {f"q_{s}": v for s, v in zip(decisions.SLEEVES, values["sleeve_weights"], strict=True)}


def _form(results: Results) -> None:
    port = wiring.decisions()
    every = port.every_week() and st.toggle(
        "All 365 weeks of 2013–2019 (the market data are on this machine)", key="every", bind=show.BIND
    )
    if every:
        weeks = lab.days(port.dates(), results)
    else:
        stored = decisions.dates(results)
        weeks = pd.DataFrame({"date": stored.date, "label": stored.date + " " + stored.kind, "stored": True})
    v = _as_shown(lab.frozen_values(results))
    with st.form("lab", border=True):
        a, b, c = st.columns(3)
        first = list(weeks.date).index(FIRST_WEEK)
        week = a.selectbox("Week", weeks.label, index=first, key="week", bind=show.BIND, help=said.WEEK)
        start = b.selectbox("Starting book", STARTS, key="start", bind=show.BIND, help=said.START)
        size = c.selectbox("Fund size", SIZES, key="size", bind=show.BIND, help=said.SIZE)
        methods = st.pills(
            "Methods",
            METHODS,
            selection_mode="multi",
            default=said.EXAMPLES[0].methods,
            key="solve",
            bind=show.BIND,
            help=said.METHODS,
        )
        values = _forecast(v) | _models(v) | _fund(v)
        pressed = st.form_submit_button("Solve", type="primary", icon=":material/play_arrow:")
    if not (pressed or st.session_state.pop(GO, False)):
        return
    if not methods:
        st.warning("Choose at least one method.")
        return
    chosen = weeks[weeks.label == week].iloc[0]
    begin = STARTS[start]
    if not chosen.stored:
        begin = CASH  # said above the answer
    st.session_state[CHOICE] = lab.choose(results, chosen.date, methods, begin, SIZES[size], values)


def _slider(name: str, value: float, low: float, high: float, step: float, fmt: str | None = None) -> float:
    title, what = said.CONTROLS[name]
    found = st.slider(
        title, float(low), float(high), float(value), step, fmt, key=name, bind=show.BIND, help=what
    )
    return round(found / 100 if name in PER_CENT else found, 6)


def _one_of(name: str, options: tuple, value: object) -> object:
    title, what = said.CONTROLS[name]
    return st.segmented_control(
        title, options, default=value, required=True, key=name, bind=show.BIND, help=what
    )


def _forecast(v: Mapping) -> dict[str, object]:
    with st.expander("Forecast"):
        theta = _slider("theta", v["theta"], 0.25, 1.0, 0.05)
        title, what = said.CONTROLS["sleeve_weights"]
        st.markdown(f"{title}. {what}")
        weights = []
        for cell, s in zip(st.columns(len(decisions.SLEEVES)), decisions.SLEEVES, strict=True):
            with cell:
                weights.append(st.slider(s, 0.0, 2.0, v[f"q_{s}"], 0.25, key=f"q_{s}", bind=show.BIND))
    return {"theta": theta, "sleeve_weights": tuple(float(w) for w in weights)}


def _models(v: Mapping) -> dict[str, object]:
    with st.expander("Models"):
        left, right = st.columns(2, gap="large")
        with left:
            out = {
                "lam": _slider("lam", v["lam"], 0.0, 0.2, 0.01),
                "beta": _slider("beta", v["beta"], 90, 99, 1.0, "%.0f"),
                "lam_mv": _slider("lam_mv", v["lam_mv"], 1, 50, 1.0, "%.0f"),
                "eps": _slider("eps", v["eps"], 0.5, 10, 0.5, "%.1f"),
                "cc_form": _one_of("cc_form", ("A", "B"), v["cc_form"]),
            }
        with right:
            out |= {
                "n": _one_of("n", (50, 100, 250), v["n"]),
                "n_chance": _one_of("n_chance", (50, 100, 250), v["n_chance"]),
                "lam_ms": _slider("lam_ms", v["lam_ms"], 0.0, 0.2, 0.01),
                "H": _one_of("H", (1, 2, 3, 4), v["H"]),
            }
            title, what = said.CONTROLS["tree_no"]
            out["tree_no"] = int(
                st.number_input(title, 1, 20, v["tree_no"], key="tree_no", bind=show.BIND, help=what)
            )
            title, what = said.CONTROLS["cap_from_tree"]
            out["cap_from_tree"] = st.toggle(
                title, v["cap_from_tree"], key="cap_from_tree", bind=show.BIND, help=what
            )
    return out


def _fund(v: Mapping) -> dict[str, object]:
    with st.expander("Fund: limits and costs"):
        cells = st.columns(3, gap="large")
        with cells[0]:
            leverage = _slider("leverage", v["leverage"], 2, 6, 0.5, "%.1f")
        with cells[1]:
            share = _slider("trade_share", v["trade_share"], 5, 25, 1.0, "%.0f")
        with cells[2]:
            costs = _slider("cost_multiplier", v["cost_multiplier"], 0.5, 3.0, 0.25)
    return {"leverage": leverage, "trade_share": share, "cost_multiplier": costs}


# ------------------------------------------------------------------------------ the solves
def _key(choice: lab.Choice, method: str) -> str:
    return choice.request(method).key(wiring.decisions().frozen().code_version)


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
                books[key] = wiring.decisions().decide(choice.request(m))
            judged = wiring.decisions().judge(books[key], choice.n)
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
        return f"Solving {', '.join(batch)}…{first}"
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
    return lab.study_book(wiring.decisions().saved(choice.date, method), choice.start)


# ------------------------------------------------------------------------------ the answer
def _head(results: Results, choice: lab.Choice) -> None:
    """The week, the start, and every setting that differs from the study."""
    day = pd.Timestamp(choice.date)
    start = "Each method starts from its own book in the study" if choice.start == STUDY else "Start: cash"
    if choice.date not in set(decisions.dates(results).date):
        start += ", because the study's own books are stored for its 24 dates only"
    size = "" if choice.nav is None else f"; the fund holds \\{_size(choice.nav)}"
    st.subheader(f"{day.day} {day:%B %Y}", anchor="answer")
    st.markdown(f"{start}{size}. {_changed(results, choice)}")


def _size(nav: float) -> str:
    """The fund size as the control writes it: $5bn."""
    return next(name for name, value in SIZES.items() if value == nav)


def _changed(results: Results, choice: lab.Choice) -> str:
    if not choice.changes:
        return "Every other setting is that of the study."
    frozen = lab.frozen_values(results)
    said_so = [
        f"{said.CONTROLS[k][0].removesuffix(', %')}: **{_value(k, v)}** (study: {_value(k, frozen[k])})"
        for k, v in choice.changes.items()
    ]
    text = "Changed: " + "; ".join(said_so) + "."
    idle = [said.CONTROLS[k][0].removesuffix(", %") for k in lab.unused(choice)]
    if idle:
        text += f" *Not used by the chosen methods: {', '.join(idle)}.*"
    return text


def _value(name: str, v: object) -> str:
    if name in PER_CENT:
        return percent(v, 1 if name == "eps" else 0)
    if isinstance(v, tuple):
        return ", ".join(f"{s} {plain(q)}" for s, q in zip(decisions.SLEEVES, v, strict=True))
    if isinstance(v, bool):
        return "on" if v else "off"
    return plain(v) if isinstance(v, int | float) else str(v)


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
            f"{', '.join(empty)} hold{'s' if len(empty) == 1 else ''} nothing this week: with these "
            "settings no position is worth its cost and its risk to the model."
        )
    if VIEW in st.session_state:  # asked by an example; the control itself is forgotten during a wait
        st.session_state["show"] = st.session_state.pop(VIEW)
    view = st.segmented_control(
        "Show", list(VIEWS), default="Books", required=True, key="show", bind=show.BIND
    )
    st.caption(said.VIEWS[view])
    VIEWS[view](results, choice, solved, palette(show.dark()))
    links.to("methods", "How each method works")


def _check(choice: lab.Choice, solved: dict[str, lab.Solved]) -> None:
    """With the settings of the study, the books must be those of the study."""
    known = {m: s for m, s in solved.items() if s.study is not None}
    if not choice.as_in_the_study or not known:
        return
    gaps = {m: float(abs(s.decision.book - s.study).max()) for m, s in known.items()}
    other, top = [m for m, gap in gaps.items() if gap > SAME], max(gaps.values())
    if not other:
        st.success(
            "These are the books that the study saved: "
            + (f"no position differs by more than {top:.0e} of NAV." if top else "no position differs."),
            icon=":material/check:",
        )
    elif other == ["CC"]:
        st.info(
            "The book of CC differs a little from the saved one. Its search stops at any book within "
            "0.01 bp of the smallest cost, and another processor can stop at a neighbour."
        )
    else:
        st.error(f"The book of {', '.join(other)} is not the one that the study saved: do not trust the lab.")


def _one(solved: Mapping[str, lab.Solved]) -> str:
    """The method of a view that shows a single one."""
    options = list(solved)
    if st.session_state.get("of") not in options:
        st.session_state.pop("of", None)
    code = st.segmented_control("Method", options, default=options[-1], required=True, key="of")
    st.caption(full_name(code) + ".")
    return code


def _books(results: Results, choice: lab.Choice, solved: dict[str, lab.Solved], p: Palette) -> None:
    data = lab.books(solved, results)
    if data.empty:
        st.info("No method holds a position.")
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
        st.info("No method holds a position, so no limit is used.")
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
    said_so = "; ".join(f"**{m}** {t} trades and {x} positions" for m, t, x in rows)
    st.markdown(f"Each instrument also has a largest trade and a largest position. At that limit: {said_so}.")


def _trades(results: Results, choice: lab.Choice, solved: dict[str, lab.Solved], p: Palette) -> None:
    code = _one(solved)
    data = lab.trades(solved[code], results)
    if data.empty:
        st.info(f"{code} held nothing and trades nothing.")
        return
    show.figure(
        lessons.book(data[["ticker", "class", "before", "after", "trade"]], code, p),
        "lab_trades",
        "From the starting book to the new one",
        "Diamond: the position held. Dot: the position chosen. The line between them is the trade.",
    )
    st.markdown("##### The orders")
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
        f"Next week in {choice.n} scenarios",
        "One stroke per scenario. The loss includes today's costs and the cheapest forced trades after a "
        f"broken limit. The CVaR is the mean of the {percent(1 - beta, 0)} largest losses. Every book is "
        "judged with the forecast of the fund"
        + (", SP-MS too, whose own model believes other sleeve weights." if "SP-MS" in solved else "."),
    )
    code = _one(solved)
    s, row = solved[code], tails.set_index("method").loc[code]
    marks = [figures.Line(row["var"], f"VaR {level}:"), figures.Line(row["cvar"], f"CVaR {level}:")]
    if (abs(s.decision.book) < decisions.SMALL).all():
        st.info(f"{code} holds nothing: every scenario gives the same result.")
        return
    show.figure(
        lessons.scenario_losses(s.judged.loss, s.judged.broken, p, marks=marks),
        "lab_losses",
        f"The losses of {code}",
        f"{int(s.judged.broken.sum())} of {choice.n} scenarios break a limit before any forced trade; "
        f"in {int(s.judged.stuck.sum())} a limit stays broken after the trades.",
    )


def _model(results: Results, choice: lab.Choice, solved: dict[str, lab.Solved], p: Palette) -> None:
    code = _one(solved)
    s = solved[code]
    advice = lab.advice(s)
    if advice is not None:
        table, cap = advice
        st.markdown("##### The advice of the tree")
        lines = ["| Sleeve | Money, multiples of the NAV | Weight in the forecast |", "|---|---|---|"]
        lines += [
            f"| {r.sleeve} | {number(r.money, 2)} | {number(r.weight, 2)} |" for r in table.itertuples()
        ]
        st.markdown("\n".join(lines))
        st.markdown(f"The leverage limit that follows from it is **{number(cap, 2)}**. {said.TREE_COSTS}")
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
    st.markdown("##### What the solver reports")
    rows = [f"| {name} | {value} |" for name, value in lab.reported(s)]
    st.markdown("\n".join(["| What | Value |", "|---|---|", *rows]))


def _information(results: Results, choice: lab.Choice, solved: dict[str, lab.Solved], p: Palette) -> None:
    request = choice.information()
    key = "lab_information_" + request.key(wiring.decisions().frozen().code_version)
    state = st.session_state
    st.markdown(
        "Three books for the same scenarios. **B2** plans for their average, **SP** for all of them, and "
        "the third is chosen as if the scenario of next week were already known. SP is the reference, from "
        + ("the book that SP held in the study." if choice.start == STUDY else "cash.")
    )
    if key not in state:
        if not st.button(f"Compute (about {choice.n} small linear programs)", key="lab_information"):
            return
        state[key] = "asked"
    if state[key] == "asked":
        frame.announce(f"{key}_shown", f"Solving one linear program for each of {choice.n} scenarios…")
        state[key] = wiring.decisions().information(request)
    _worth_knowing(state[key])


def _worth_knowing(i: Information) -> None:
    with st.container(horizontal=True, gap="large"):
        st.metric("VSS", f"{number(i.vss, 2)} bp", width="content", help="Value of the stochastic solution")
        if i.vss_lam is not None:
            st.metric(
                f"VSS with λ = {plain(i.lam)}",
                f"{number(i.vss_lam, 2)} bp",
                width="content",
                help="The same, when large losses have a price in the objective",
            )
        st.metric(
            "EVPI", f"{number(i.evpi, 0)} bp", width="content", help="Expected value of perfect information"
        )
    rows = (
        ("B2, the book of the average scenario (EEV)", i.eev),
        ("SP, one book for all scenarios (RP)", i.rp),
        ("One book per scenario, if the week were known (WS)", i.ws),
    )
    lines = [f"| {name} | {number(-value, 2)} |" for name, value in rows]
    st.markdown("\n".join(["| Book | Expected gain after costs, bp |", "|---|---|", *lines]))
    same = "are the same book" if i.distance < 1e-6 else f"differ by {number(i.distance, 2)} of NAV in total"
    averse = (
        f" With a price on large losses, the book of B2 is judged by the objective of SP-CVaR: it is "
        f"{number(i.vss_lam, 2)} bp worse than the book of SP-CVaR, because an average hides the losses."
        if i.vss_lam
        else ""
    )
    st.markdown(
        f"**How to read it.** The VSS is the gain of SP over B2. This week the books of B2 and SP {same}."
        f"{averse} The EVPI is the gain of knowing the week over SP. It is large because nobody can choose "
        "the right side of thirty markets in advance: it measures the uncertainty, not something a better "
        "model could earn."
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
