"""What the pages of the lab share: the settings of a form, how a change is said, and the engine."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

import streamlit as st

from ... import wiring
from ...content import lab as said
from ...content.language import clauses, listed, t
from ...ports import Decisions, Results
from ...services import decisions, lab
from ...services.words import percent, plain
from .. import show

ENGINE = "lab_engine"  # the engine on the data of this visitor, when they gave a file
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


def engine() -> Decisions:
    """The research package on the visitor's own data if they gave them, as the machine has it otherwise."""
    return st.session_state.get(ENGINE) or wiring.decisions()


def use(theirs: Decisions) -> None:
    """From now on this session, and no other one, works on the visitor's data."""
    st.session_state[ENGINE] = theirs


# ------------------------------------------------------------------------------ the form
def as_shown(values: Mapping[str, object]) -> dict[str, object]:
    """Settings as the controls hold them: per cent for shares, one control for each sleeve."""
    out = {k: round(100 * v, 4) if k in PER_CENT else v for k, v in values.items() if k != "sleeve_weights"}
    return out | {f"q_{s}": v for s, v in zip(decisions.SLEEVES, values["sleeve_weights"], strict=True)}


def settings(v: Mapping) -> dict[str, object]:
    """The three groups of controls. ``v``: where they stand at first, from ``as_shown``."""
    return _forecast(v) | _models(v) | _fund(v)


def _slider(name: str, value: float, low: float, high: float, step: float, fmt: str | None = None) -> float:
    title, what = said.CONTROLS[name]
    found = st.slider(
        t(title), float(low), float(high), float(value), step, fmt, **show.linked(name), help=t(what)
    )
    return round(found / 100 if name in PER_CENT else found, 6)


def _one_of(name: str, options: tuple, value: object) -> object:
    title, what = said.CONTROLS[name]
    return st.segmented_control(
        t(title), options, default=value, required=True, **show.linked(name), help=t(what)
    )


def _forecast(v: Mapping) -> dict[str, object]:
    with st.expander(t("Forecast")):
        theta = _slider("theta", v["theta"], 0.25, 1.0, 0.05)
        title, what = said.CONTROLS["sleeve_weights"]
        st.markdown(t("{title}. {what}", title=title, what=what))
        weights = []
        for cell, s in zip(st.columns(len(decisions.SLEEVES)), decisions.SLEEVES, strict=True):
            with cell:
                weights.append(st.slider(s, 0.0, 2.0, v[f"q_{s}"], 0.25, **show.linked(f"q_{s}")))
    return {"theta": theta, "sleeve_weights": tuple(float(w) for w in weights)}


def _models(v: Mapping) -> dict[str, object]:
    with st.expander(t("Models")):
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
                st.number_input(t(title), 1, 20, v["tree_no"], **show.linked("tree_no"), help=t(what))
            )
            title, what = said.CONTROLS["cap_from_tree"]
            out["cap_from_tree"] = st.toggle(
                t(title), v["cap_from_tree"], **show.linked("cap_from_tree"), help=t(what)
            )
    return out


def _fund(v: Mapping) -> dict[str, object]:
    with st.expander(t("Fund: limits and costs")):
        cells = st.columns(3, gap="large")
        with cells[0]:
            leverage = _slider("leverage", v["leverage"], 2, 6, 0.5, "%.1f")
        with cells[1]:
            share = _slider("trade_share", v["trade_share"], 5, 25, 1.0, "%.0f")
        with cells[2]:
            costs = _slider("cost_multiplier", v["cost_multiplier"], 0.5, 3.0, 0.25)
    return {"leverage": leverage, "trade_share": share, "cost_multiplier": costs}


# ------------------------------------------------------------------------------ in words
def size_name(nav: float) -> str:
    """The fund size as the control writes it: $5bn."""
    return next(name for name, value in SIZES.items() if value == nav)


def changed(results: Results, changes: Mapping[str, object], unused: Sequence[str]) -> str:
    """What differs from the study; ``unused``: changed settings that no chosen method reads."""
    if not changes:
        return t("Every other setting is that of the study.")
    frozen = lab.frozen_values(results)
    said_so = [
        t(
            "{setting}: **{value}** (study: {studys})",
            setting=_name(k),
            value=_value(k, v),
            studys=_value(k, frozen[k]),
        )
        for k, v in changes.items()
    ]
    text = t("Changed: {settings}.", settings=clauses(said_so))
    idle = [_name(k) for k in unused]
    if idle:
        text += t(" *Not used by the chosen methods: {settings}.*", settings=listed(idle))
    return text


def _name(setting: str) -> str:
    return t(said.CONTROLS[setting][0]).removesuffix(", %").removesuffix("（%）")


def about(what: str, changes: Mapping[str, object], nav: float | None) -> str:
    """The line of a download that says whose settings these are, in English like the whole file. The
    first line names the study's."""
    every = {**changes, **({} if nav is None else {"nav": nav})}
    differs = "; ".join(f"{k}={v}" for k, v in every.items()) or "nothing"
    return f"exploration in the lab, in-sample, not a result of the study; {what}; changed: {differs}"


def _value(name: str, v: object) -> str:
    if name in PER_CENT:
        return percent(v, 1 if name == "eps" else 0)
    if isinstance(v, tuple):
        return ", ".join(f"{s} {plain(q)}" for s, q in zip(decisions.SLEEVES, v, strict=True))
    if isinstance(v, bool):
        return "on" if v else "off"
    return plain(v) if isinstance(v, int | float) else str(v)


# ------------------------------------------------------------------------------ in a chart
def around(values) -> tuple[float, float]:
    """An axis for wealth that starts near the lowest value: nothing is measured from zero there."""
    return math.floor(10 * values.min()) / 10, math.ceil(10 * values.max()) / 10
