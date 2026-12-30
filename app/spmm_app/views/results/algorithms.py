"""Algorithms: do the three ways to solve the multistage model reach the same optimum, and how fast?"""

from __future__ import annotations

import math

import streamlit as st

from ... import wiring
from ...charts import studies
from ...charts.palette import Palette
from ...content.language import listed, t
from ...ports import Results
from ...services import experiments as ex
from . import parts

STATES = {  # how a run ended -> status colour and sign
    "at the optimum": ("good", "✓"),
    "iteration limit": ("warning", "…"),
    "paths still disagree": ("serious", "≠"),
    "stopped at a wrong point": ("critical", "✗"),
}
CHECK_TEXT = {
    "As in the report": "The study's comparison: three stages, 512 paths, λ = 0.05.",
    "Without the CVaR term": "The same trees with λ = 0: the paths no longer share a risk measure.",
    "Adaptive rule as published": "The adaptive runs again, with the two tests of the published rule.",
}


def render() -> None:
    st.title(t("Algorithms"))
    st.markdown(
        t(
            "The multistage model can be written as one large linear program (the **extensive form**), "
            "solved path by path with a penalty on disagreement (**progressive hedging**, PH), or stage by "
            "stage with cuts (**SDDP**). Do they reach the same optimum, and how fast?"
        )
    )
    results = wiring.results()
    p = parts.validation_only(results)
    f = ex.algorithm_facts(results)
    runs, _, largest = f["no_cvar_adaptive"]
    low, high = f["ph_wrong_gap"]
    parts.answer(
        t(
            "SDDP reaches the optimum on every tree, in {fewest} to {most} "
            "iterations and under 3 seconds. Progressive hedging is less reliable: {ph_wrong} of its "
            "{ph_runs} runs stop {low:.0f} to {high:.0f} bp away from the optimum, all with the "
            "adaptive penalty and on the two dates where the CVaR term must hold back a bet. Without "
            "the CVaR term none of its runs stops at a wrong point: the {runs} adaptive runs end "
            "within {largest:.3f} bp of the optimum. For trees of this size the extensive form is exact "
            "and fast enough.",
            fewest=f["sddp_iterations"][0],
            most=f["sddp_iterations"][1],
            ph_wrong=f["ph_wrong"],
            ph_runs=f["ph_runs"],
            low=low,
            high=high,
            runs=runs,
            largest=math.ceil(1000 * largest) / 1000,
        )
    )
    _ends(results, p)
    st.divider()
    _convergence(results, p)
    st.divider()
    _larger(results, f)


def _ends(results: Results, p: Palette) -> None:
    st.subheader(t("How each run ended"))
    check = st.pills(
        t("Comparison"),
        list(ex.CHECKS),
        default="As in the report",
        format_func=t,
        required=True,
        **parts.linked("check"),
        wrap=True,
    )
    data = ex.runs_of_algorithms(results, check)
    fig = studies.outcomes(
        data,
        p,
        rows=[a for a in ex.ALGORITHMS.values() if a in set(data.row)],
        columns=ex.tree_names(results),
        states=STATES,
    )
    parts.figure(
        fig,
        f"algorithms_{list(ex.CHECKS).index(check)}",
        "End and computing time, by tree",
        t(
            "{what} The columns are the trees of four dates: two calm, two stress. PH uses a "
            "fixed or an adaptive penalty, in multiples of a reference (0.1× to 10×), and stops "
            "after 500 iterations at the latest.",
            what=CHECK_TEXT[check],
        ),
    )


def _convergence(results: Results, p: Palette) -> None:
    st.subheader(t("Convergence on one tree"))
    names = ex.tree_names(results)
    tree = st.pills(t("Tree"), names, default=names[0], required=True, **parts.linked("tree"), wrap=True)
    order = tuple(ex.RULES.values())
    for what, title, read, options in (
        (
            "stopping",
            "Progressive hedging: its stopping measure",
            "PH stops when this number is small: the paths agree, and the plan no longer moves. Log scale.",
            {"y_scale": "log", "axis_format": "~g", "fmt": ".1e", "title": "stopping measure"},
        ),
        (
            "distance",
            "Progressive hedging: distance of its plan to the optimum",
            "The same runs against the true optimum. A line that ends away from zero stopped at a wrong "
            "point; a value below zero only means that the paths still disagree.",
            {
                "y_scale": "symlog",
                "y_values": (-100, -10, 0, 10, 100),
                "axis_format": ".0f",
                "fmt": ".3f",
                "title": "bp of wealth",
            },
        ),
        (
            "penalty",
            "Progressive hedging: the penalty",
            "In multiples of the reference penalty, log scale. When it grows by a factor of ten thousand, "
            "the paths are forced to agree before they are right.",
            {"y_scale": "log", "axis_format": "~g", "fmt": ",.3g", "title": "penalty, multiples"},
        ),
    ):
        fig = studies.curves(
            ex.hedging(results, tree, what),
            p,
            x="iteration",
            order=order,
            x_title="iteration",
            label=title,
            height=280,
            **options,
        )
        parts.figure(fig, f"ph_{what}_{tree}", title, read)
    fig = studies.curves(
        ex.bounds(results, tree),
        p,
        x="iteration",
        order=tuple(ex.BOUNDS.values()),
        x_title="iteration",
        title="bp from the optimum",
        label="Bounds of SDDP",
        fmt=".3f",
        axis_format=",.0f",
        y_scale="symlog",
        y_values=(-10000, -100, 0, 100, 10000),
        points=True,
        height=300,
    )
    parts.figure(
        fig,
        f"sddp_{tree}",
        "SDDP: its bounds",
        "The optimum lies between the lower and the exact upper bound, which meet at the end. The mean of "
        "a few simulated paths, the usual upper bound, jumps around it. Log scale on both sides of zero.",
    )


def _larger(results: Results, f: dict) -> None:
    st.subheader(t("Larger trees"))
    ef, ph = f["large_ef"], f["large_ph_minutes"]
    gap = f["large_ph_gap"]
    paths = listed((f"{n:,}" for n in f["large_paths"]), " and ")
    st.markdown(
        t(
            "On trees of {paths} paths, for the two difficult dates, the extensive form takes "
            "{ef_0:.0f} to {ef_1:.0f} seconds and SDDP under 3 seconds. Progressive hedging takes "
            "{ph_0:.0f} to {ph_1:.0f} minutes and stops {gap_0:.0f} to {gap_1:.0f} bp away from the "
            "optimum.",
            paths=paths,
            ef_0=ef[0],
            ef_1=ef[1],
            ph_0=ph[0],
            ph_1=ph[1],
            gap_0=gap[0],
            gap_1=gap[1],
        )
    )
    parts.table(
        ex.larger_trees(results),
        "algorithms_larger_trees",
        {"seconds": ".1f", "gap": ".3f"},
        {
            "tree": ("Tree", ""),
            "paths": ("Paths", "Number of paths of the tree"),
            "algorithm": ("Algorithm", ""),
            "seconds": ("Seconds", ""),
            "gap": ("Distance (bp)", "Distance of the plan to the optimum of the extensive form"),
            "ended": ("Ended", ""),
        },
    )
