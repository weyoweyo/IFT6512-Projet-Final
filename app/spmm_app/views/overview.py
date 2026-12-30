"""Overview: the landing page. A first version; the full page comes with section 1 (memo 18 §2)."""

from __future__ import annotations

import streamlit as st

from .. import content

INTRO = """
A fund with $100M of capital rebalances, every week, a leveraged book of 30 instruments: sector,
country and commodity ETFs and six futures. Five rule-based strategies give the return forecasts.
Seven methods then build the book: three baselines (an equal-risk rule, a mean-value model and a
mean–variance model) and four stochastic programs (a chance-constrained model, a two-stage model
without and with a CVaR term, and a two-stage model guided by a multistage model).

The methods are compared in a backtest with trading costs. Their settings were chosen on
2013–2019 and then frozen; 2020–2026 was run once, after the freeze.

**The question.** Does stochastic programming improve the return, the control of risk or the
cost of trading of such a fund? The study counts "no" as a valid answer.
"""

SECTIONS = (
    (
        "The study",
        "The problem, the data and the 30 instruments, each of the seven methods (objective, constraints, "
        "scenarios, how it is solved), the backtest and its measures, and how a desk would use them",
    ),
    (
        "Results",
        "The saved results of the study: performance, costs, risk and limits, the stochastic programming "
        "measures (VSS, EVPI), the algorithms",
    ),
    ("Lab", "The models of the study, solved in your browser with your own settings"),
)

BUILDING = (
    "This site is being built, one section at a time. Today the Results section holds its first four "
    "pages: the scoreboard, performance, costs and trading, risk and limits. The method pages and the lab "
    "come next. The About page shows that the research code of the study runs unchanged where you are."
)


def render() -> None:
    st.title(content.STUDY_TITLE)
    st.markdown(INTRO)
    st.info(BUILDING)
    st.subheader("What the app will hold")
    rows = ["| Section | What it holds |", "|---|---|"] + [
        f"| **{name}** | {text} |" for name, text in SECTIONS
    ]
    st.markdown("\n".join(rows))
