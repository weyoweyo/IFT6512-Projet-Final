"""Methods: what the seven methods share, then one card per method, always with the same twelve parts."""

from __future__ import annotations

from collections.abc import Callable

import pandas as pd
import streamlit as st

from ...charts import figures, lessons
from ...content.cards import CARDS, PARTS, TITLES, Card
from ...content.formulas import AFTER, TODAY, aligned
from ...content.language import day, known, t
from ...content.methods import METHODS, NAMES, full_name
from ...services import cards, decisions
from ...services import results as saved
from ...services.words import number, percent
from .. import links, show
from . import parts

QUESTION = """
Seven methods answer the same question every week: *which positions should the fund hold until next
week?* They get the same data, the same limits and the same costs. They differ in how they see next
week, and in what they dislike.
"""
SEES = {
    "B1": ("equal risk from the five sleeves; no optimization", "a covariance matrix", "a fixed target"),
    "B2": ("the model of SP with one scenario", "its average", "no"),
    "B3": ("expected gain minus a price on the variance", "average and covariance", "yes: the variance"),
    "CC": ("a book that rarely breaks a limit", "«n_cc» scenarios", "yes: the number of bad weeks"),
    "SP": ("plans the trades that a bad week would force", "«n» scenarios", "no"),
    "SP-CVaR": ("the same, and dislikes large losses", "«n» scenarios", "yes: the size of the worst losses"),
    "SP-MS": ("SP-CVaR, advised by a plan over «H» weeks", "a tree, then «n» scenarios", "yes: as SP-CVaR"),
}
SHARED_SYMBOLS = (
    (
        "$x_0$; $u^+$, $u^-$; $x^+$, $x^-$",
        "book held before the decision; buys and sells; long and short positions after them",
    ),
    (
        "$B^+$, $B^-$",
        "the 24 limits: each row is one limit, divided by its cap, so that 1 means *fully used*",
    ),
    ("$\\bar x$, $\\bar v$", "largest position and largest trade allowed in each instrument"),
    (
        "$\\zeta_0$",
        "what is still above a limit after today's trades; a large penalty keeps it at zero whenever "
        "possible",
    ),
    (
        "$r_s$, $\\sigma_s$",
        "returns of the 30 instruments in scenario $s$; how much volatility rises (1 = unchanged)",
    ),
    (
        "$V_s$, $G_s$",
        "NAV after the week; use of each limit minus what is allowed. All limits hold when $G_s\\le 0$",
    ),
)
MEASURES = {  # column of a run -> (name, how it is written)
    "net_annual_return": ("Net return per year", lambda x: percent(x)),
    "sharpe": ("Sharpe ratio", lambda x: number(x, 2)),
    "volatility": ("Volatility per year", lambda x: percent(x)),
    "max_drawdown": ("Largest fall from a peak", lambda x: percent(x)),
    "turnover": ("Turnover, NAV per year", lambda x: number(x, 1)),
    "costs": ("Trading costs per year", lambda x: percent(x)),
    "leverage_mean": ("Mean leverage (limit 4)", lambda x: number(x, 2)),
    "breach_freq": ("Weeks that start above a limit", lambda x: percent(x)),
}


def render() -> None:
    page = parts.page("Methods", QUESTION)
    page = _with(page, {"n_cc": cards.facts(page.results, "CC")["n_cc"]})
    rows = []
    for m in METHODS:
        does, sees, dislikes = (page.written(text) for text in SEES[m])
        rows.append(
            (
                f"**{m}**  \n{known(NAMES[m])}",
                does,
                t(
                    "*Sees next week as* {sees}.  \n*Dislikes risk:* {dislikes}.",
                    sees=sees,
                    dislikes=dislikes,
                ),
            )
        )
    parts.boxes(rows, (3, 4, 5))
    with st.expander(t("What all the models share: notation and today's constraints")):
        _shared(page)

    st.divider()
    first = st.segmented_control(
        t("Method"), METHODS, default="SP", required=True, **show.linked("method"), width="stretch"
    )
    row = st.container(horizontal=True, gap="medium", vertical_alignment="bottom")
    with row:
        date = parts.week(page.results)
        others = [m for m in METHODS if m != first]
        second = st.selectbox(
            t("Compare with"),
            others,
            index=None,
            placeholder=t("another method"),
            **show.linked("with"),
            width=230,
        )
    if second is None:
        _card(page, first, date)
    else:
        _side_by_side(page, first, second, date)


def _with(page: parts.Page, more: dict[str, str]) -> parts.Page:
    return parts.Page(page.results, {**page.numbers, **more}, page.references, page.p)


def _shared(page: parts.Page) -> None:
    st.markdown(t("Positions, trades and costs are shares of today's NAV, which is set to 1."))
    parts.table(("Symbol", "Meaning"), SHARED_SYMBOLS)
    st.markdown(t("##### Today's constraints"))
    st.latex(aligned(TODAY.lines))
    page.say(
        "The new book is the old one plus the trades. It respects the 24 limits (or pays the penalty $M_0$ "
        "= «M0» on what is still too much), the largest position and the largest trade."
    )
    st.markdown(t("##### The fund one week later, before any new trade"))
    st.latex(aligned(AFTER.lines))
    page.say(
        "Positions move with their returns ($\\circ$ is the product entry by entry), and so does the NAV. "
        "In $\\mathbf{1}_{\\sigma_s}$ the entry of the leverage limit is $1/\\sigma_s$: if volatility "
        "doubles, only half of the leverage is allowed."
    )


# ------------------------------------------------------------------------------ the card
def _card(page: parts.Page, method: str, date: str) -> None:
    card = _written(page, method)
    st.header(full_name(method), anchor="card")
    links = " · ".join(f"[{i}. {t(TITLES[p])}](#{_anchor(p)})" for i, p in enumerate(PARTS, 1))
    st.caption(links)
    for i, part in enumerate(PARTS, 1):
        st.subheader(f"{i}. {t(TITLES[part])}", anchor=_anchor(part))
        _draw(page, method, card, part, date, "")


def _side_by_side(page: parts.Page, first: str, second: str, date: str) -> None:
    both = [(m, _written(page, m)) for m in (first, second)]
    for cell, (method, _) in zip(st.columns(2, gap="large"), both, strict=True):
        cell.header(full_name(method))
    for i, part in enumerate(PARTS, 1):
        st.subheader(f"{i}. {t(TITLES[part])}", anchor=_anchor(part))
        for cell, (method, card) in zip(st.columns(2, gap="large"), both, strict=True):
            with cell:
                st.caption(f"**{method}**")
                _draw(page, method, card, part, date, f"_{method}")


def _written(page: parts.Page, method: str) -> Card:
    return cards.written(CARDS[method], cards.facts(page.results, method), page.references)


def _anchor(part: str) -> str:
    return f"part-{part}"


def _draw(page: parts.Page, method: str, card: Card, part: str, date: str, key: str) -> None:
    content = getattr(card, part)
    if part == "decision":
        _decision(page, method, date, content, key)
    elif part == "found":
        st.markdown(content)
        _measures(page, method)
    elif isinstance(content, str):
        st.markdown(content)
    elif part in ("stages", "objective", "constraints"):
        DRAW[part](content, stacked=bool(key))  # two cards side by side leave little width
    else:
        DRAW[part](content)


def _stages(s, stacked: bool) -> None:
    rows = (
        ("Known today", s.known_today),
        ("Decided today", s.decided_today),
        ("Seen one week later", s.seen_later),
        ("Decided one week later", s.decided_later),
    )
    parts.moments(rows, stacked)


def _symbols(rows) -> None:
    parts.table(("Symbol", "Meaning", "Unit or value"), rows)


def _objective(o, stacked: bool) -> None:
    if o.before:
        st.markdown(o.before)
    st.latex(aligned(o.lines))
    st.markdown(t("**How to read it, term by term**"))
    parts.readings(o.terms, stacked)


def _solved(s) -> None:
    rows = [("Class of problem", s.kind), ("Solver", s.solver)]
    if s.variables:
        # the constants that are not needed vary with the week
        kinds = t(" ({integers} of them binary)", integers=s.integers) if s.integers else ""
        about = t("about ") if s.integers else ""
        rows.append(
            (
                "Size",
                t(
                    "{variables:,} variables{kinds}, {about}{constraints:,} constraints",
                    variables=s.variables,
                    kinds=kinds,
                    about=about,
                    constraints=s.constraints,
                ),
            )
        )
    parts.table(("What", "At the frozen settings"), rows)
    st.markdown(s.point)


def _settings(rows) -> None:
    for s in rows:
        tried = "" if s.tried == known("none") else t("Tried: {tried}. ", tried=s.tried)
        st.markdown(
            t(
                "- **{name}**. {tried}Used: **{chosen}**. {why}",
                name=s.name,
                tried=tried,
                chosen=s.chosen,
                why=s.why,
            )
        )


def _judged(j) -> None:
    st.markdown(t("**Strengths**") + "\n" + "\n".join(f"- {line}" for line in j.strengths))
    st.markdown(t("**Weaknesses**") + "\n" + "\n".join(f"- {line}" for line in j.weaknesses))
    st.markdown(
        t("**Compare it with**")
        + "\n"
        + "\n".join(t("- **{method}**. {text}", method=w.method, text=w.measures) for w in j.twins)
    )


def _theory(theory) -> None:
    st.markdown(theory.text)
    st.markdown(t("**In the code of the study**"))
    parts.code_list(theory.code)


DRAW: dict[str, Callable] = {
    "stages": _stages,
    "symbols": _symbols,
    "objective": _objective,
    "constraints": parts.readings,
    "solved": _solved,
    "settings": _settings,
    "judged": _judged,
    "theory": _theory,
}


# ------------------------------------------------------------------------------ results of the method
def _measures(page: parts.Page, method: str) -> None:
    runs = {p: saved.final_runs(page.results, p).loc[method] for p in cards.SHORT}
    rows = []
    for column, (name, write) in MEASURES.items():
        values = [
            sum(r[c] for c in cards.COSTS) / 1e4 if column == "costs" else r[column] for r in runs.values()
        ]
        rows.append((t(name), *(write(float(v)) for v in values)))
    parts.table(("Measure", "Validation 2013–2019", "Test 2020–2026"), rows)
    st.caption(
        page.written("Cash earned «cash_v» and «cash_t» per year. The Scoreboard compares the seven methods.")
    )


def _decision(page: parts.Page, method: str, date: str, look: str, key: str) -> None:
    e = decisions.explain(page.results, date, method)
    before, after = e.leverage
    st.markdown(
        t(
            "**{date}**, a {kind} date (VIX {vix:.1f}). The fund held \\${nav:,.1f} "
            "million. Leverage: {before} before the decision, {after} after it; the limit is 4. "
            "{look}",
            date=day(pd.Timestamp(date)),
            kind=e.kind,
            vix=e.vix,
            nav=e.nav / 1e6,
            before=number(before, 2),
            after=number(after, 2),
            look=look,
        )
    )
    if e.advice is not None:
        _advice(e)
    show.figure(
        lessons.book(e.positions, method, page.p),
        f"decision_book{key}",
        "The book before and after",
        "Diamond: the position held. Dot: the position chosen. The line between them is the trade.",
    )
    left, right = st.columns(2, gap="large") if not key else (st.container(), st.container())
    with left:
        show.figure(
            figures.steps(
                e.worth, page.p, title="basis points of NAV", label="Value, bp", fmt="+,.2f", tip="+,.1f"
            ),
            f"decision_worth{key}",
            "What the decision is worth to the model",
            "Gains to the right, costs and the price of risk to the left, for one week. What remains can "
            "be negative: every other choice, keeping the old book included, looked worse."
            if method != "B1"
            else "B1 minimizes nothing: this is what its trades look like with the forecast that the other "
            "methods use.",
        )
    with right:
        show.figure(
            lessons.shares(
                decisions.most_used(e),
                page.p,
                name="limit",
                title="share of the limit used",
                label="Share used",
                limit=figures.Line(1.0, "limit"),
            ),
            f"decision_limits{key}",
            "The limits it uses most",
            "100% is the limit. A book can start above it, because prices moved during the week before.",
        )
    level = 0.95
    var, cvar = decisions.tail(e.loss, level)
    broken = int(e.broken.sum())
    show.figure(
        lessons.scenario_losses(
            e.loss, e.broken, page.p, marks=[figures.Line(var, "VaR 95%:"), figures.Line(cvar, "CVaR 95%:")]
        ),
        f"decision_loss{key}",
        t("What next week may bring: {count} scenarios", count=len(e.loss)),
        t(
            "The loss of the new book in each scenario of that week, today's costs included; {en_many} "
            "a limit before any forced trade.",
            broken=broken,
            en_many="one of them breaks" if broken == 1 else f"{broken} of them break",
        ),
    )
    links.to("decision", "Solve this week yourself", {"week": f"{date} {e.kind}", "solve": method})


def _advice(e: decisions.Explained) -> None:
    st.markdown(t("**The advice of the tree**"))
    rows = [(r.sleeve, number(r.money, 2), number(r.weight, 2)) for r in e.advice.itertuples()]
    parts.table(("Sleeve", "Money, multiples of the NAV", "Weight in the forecast"), rows)
    st.markdown(t("The leverage cap that follows from it is **{cap}**.", cap=number(e.cap, 2)))
