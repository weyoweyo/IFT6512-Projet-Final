"""Solving the tree: one large program, or many small ones that must agree."""

from __future__ import annotations

import streamlit as st

from ...charts import lessons as figures
from ...content import formulas
from ...content.cards.card import Code, Reading
from ...content.language import t
from ...services import lessons, quoted
from .. import links, show
from . import parts

QUESTION = """
*A plan over several weeks has one decision for every possible past. How is such a large model solved?*
"""
TREE = """
SP-MS plans on a **tree**. Each dot is a moment at which the fund decides. It knows the branch that led there
and not the ones that follow, so the tree holds **one decision per dot**, not one per path. This rule has a
name, *non-anticipativity*: a plan may not use what is not yet known [@Birge2011, section 3.4].

The tree of SP-MS has 500 paths and 656 dots. The study solves it as one program and tests two methods that
cut it into pieces, because trees grow very fast with the number of weeks.
"""
WHOLE = """
Write all decisions of all dots in one linear program and give it to a solver. This is the *extensive form*.
It is exact, and it is the reference for the two others. Its weak point is size: each new week multiplies the
number of dots.
"""
HEDGING_IDEA = """
*Progressive hedging* [@Rockafellar1991] cuts the tree **by path**. Each path plans alone, as if it knew its
future. Then the paths that share a dot are asked to agree there, and so on until they do.
"""
HEDGING_STEPS = (
    ("1. Plan alone", "One small problem per path gives the plan $X_s$ of path $s$."),
    ("2. Average", "At every shared dot, take the mean plan $\\hat X$, weighted by the probabilities."),
    ("3. Charge the difference", "Change the prices: $\\pi_s\\leftarrow\\pi_s+\\rho\\,(X_s-\\hat X_s)$."),
    (
        "4. Plan again",
        "Each path solves its problem with these prices and a penalty for being far from the mean.",
    ),
)
HEDGING_TERMS = (
    Reading(r"f_s(X)", "The objective of path $s$ alone: its loss, with its part of the CVaR."),
    Reading(
        r"(\pi^\nu_s)^\top X",
        "The price that path $s$ pays for moving away from the others. The prices add to zero.",
    ),
    Reading(
        r"\frac{\rho^\nu}{2}\bigl\|X-\hat X^\nu_s\bigr\|^2",
        "The penalty: $\\rho$ says how hard the paths are pushed to agree. Too small, they never agree; "
        "too large, they agree early on a poor plan.",
    ),
)
HEDGING_STOP = """
The method stops when the new plans are close to the last mean (first line), or after «ph_iterations»
iterations. The second line is a starting value for the penalty proposed by @Zehtabian2016. The study tries a
fixed penalty of 0.1, 1 or 10 times this value, and the **adaptive rule** of the same paper, which raises
$\\rho$ when the paths disagree and lowers it when the mean moves too much.
"""
SDDP_IDEA = """
*Stochastic dual dynamic programming* [@Pereira1991; @Shapiro2011] cuts the tree **by week**. Standing at a
dot, the fund needs only one number about the future: what it will cost, given the wealth it holds. SDDP
learns this *cost to go* with straight lines, called **cuts**.
"""
SDDP_STEPS = (
    ("1. Forward", "Draw 8 paths. Walk along each one, deciding with the present estimate of the future."),
    (
        "2. Backward",
        "From the last week to the first, solve the next week and add a cut: a line that is never above "
        "the true cost.",
    ),
    (
        "3. Compare",
        "The first week now gives a *lower bound*. The exact cost of the present plan on the whole tree is "
        "an *upper bound*.",
    ),
    ("4. Repeat", "Stop when the two bounds are within 0.01 bp."),
)
SDDP_CUT = """
A cut has the form $\\theta_l\\ge e-E^\\top(w_l,\\eta)$: $\\theta_l$ is the estimate of the future cost after
dot $l$, $w_l$ the money in each sleeve, $\\eta$ the loss threshold of the CVaR, and $(e,E)$ come from the
dual solution of the next week. Dots of the same week and market state have the same possible futures, so they
share their cuts [@Lohndorf2019].

On a small tree the upper bound can be computed exactly. On a large one it is only estimated on simulated
paths, and the usual stopping test, *the lower bound is inside the interval of the simulated mean*, is
optimistic: here it would have stopped after «sddp_early» iterations, before the bounds met.
"""
FOUND = """
- **The extensive form** is exact, and fast enough for a weekly decision. With «paths_large» paths it still
  takes at most «ef_large» seconds.
- **SDDP** reached the optimum on every tree, in «sddp_few» to «sddp_many» iterations.
- **Progressive hedging** is less reliable: «ph_converged» of its «ph_runs» runs converged. «ph_wrong» of
  them, all with the adaptive rule, stopped «ph_low» to «ph_high» bp away from the optimum, and larger trees
  took «ph_minutes» minutes. A likely reason is the CVaR: it belongs to all paths together, and a path alone
  knows only its own loss.
"""
FARMER = """
**A check on a known problem.** The farmer problem [@Birge2011, chapter 1] has a known answer: a
cost of «farmer» with the plan («farmer_plan»). The code of the study finds it with the extensive form, with
progressive hedging (fixed and adaptive) and with SDDP. A test repeats this at each change of the code.
"""
WEEKS = {0: "today", 1: "in 1 week", 2: "in 2 weeks", 3: "in 3 weeks"}


def render() -> None:
    results = parts.wiring.results()
    page = parts.page("Solving the tree", QUESTION, quoted.algorithms(results))
    page.say(TREE)
    nodes, branches = lessons.small_tree()
    show.figure(
        figures.tree(nodes, branches, page.p, WEEKS),
        "small_tree",
        "A small tree: two possible outcomes per week, three weeks",
        "Drawn to explain, not from data. The eight paths share the first dot: they must share the first "
        "decision, the only one that is carried out. Next week a new tree is built.",
    )

    st.subheader(t("1. The whole tree at once"))
    page.say(WHOLE)

    st.subheader(t("2. Progressive hedging: path by path"))
    page.say(HEDGING_IDEA)
    parts.moments(HEDGING_STEPS)
    page.say("In step 4 of iteration $\\nu$, path $s$ solves")
    parts.formula(formulas.HEDGING)
    parts.readings(HEDGING_TERMS)
    page.say("The stopping test and the reference penalty are")
    parts.formula(formulas.HEDGING_STOP)
    page.say(HEDGING_STOP)

    st.subheader(t("3. SDDP: week by week"))
    page.say(SDDP_IDEA)
    parts.moments(SDDP_STEPS)
    page.say(SDDP_CUT)

    st.subheader(t("What the study found"))
    page.say(FOUND)
    page.say(FARMER)
    links.to("algorithms", "Algorithms: every run and its convergence")
    parts.code(
        (
            Code("the tree", "src/spmm/models/tree.py", "build_tree"),
            Code("the extensive form", "src/spmm/models/multistage.py", "extensive_form"),
            Code("progressive hedging", "src/spmm/models/ph.py", "ProgressiveHedging"),
            Code("SDDP", "src/spmm/models/sddp.py", "SDDP"),
        )
    )
