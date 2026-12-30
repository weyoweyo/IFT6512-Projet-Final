"""Overview: the landing page. What the study asks, what it found, and where to go next."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from ... import content
from ...content.language import known, t
from ...content.methods import METHODS, NAMES
from ...services import results as saved
from .. import links, show
from . import parts

INTRO = """
Can **stochastic programming** help a leveraged fund that rebalances every week? The study builds seven
methods that turn the same forecasts into a portfolio, from a simple rule to a multistage stochastic
program, and compares them in a backtest with trading costs, risk limits and forced sales.
"""
FUND = (
    ("Fund size", "$100M"),
    ("Instruments", "30"),
    ("Decisions", "weekly"),
    ("Risk limits", "24"),
    ("Methods", "7"),
)
ANSWERS = (
    (
        "Do many possible weeks give a better portfolio than the average week?",
        "Not when the model looks at the average gain only. The value of the stochastic solution (VSS) is "
        "above 0.01 bp in only «SP.vss_share» of the weeks, and SP and B2 hold almost the same books. With "
        "a price on large losses (CVaR), ignoring the spread of the outcomes costs «SP-CVaR.vss_lam» bp "
        "per week in the model's own objective.",
    ),
    (
        "Which way of controlling risk works?",
        "The chance constraint (CC) started «CC.above_t» of the test weeks above a limit, against "
        "«B2.above_t» for the mean-value model. But the variance penalty of B3, a much simpler model, did "
        "the same («B3.above_t»). The CVaR penalty decides whether to open a book, not how large it is.",
    ),
    (
        "Does planning several weeks ahead help?",
        "Not reliably. The multistage advice added risk and costs, and its result depended on the random "
        "draw. As for the algorithms: SDDP converged on every tree, progressive hedging did not.",
    ),
    (
        "Do these models do better than simple methods, after costs?",
        "Not clearly. In the test CC earned «CC.ret_t» per year against «B3.ret_t» for B3 and «cash_t» for "
        "cash, but it had been behind B3 in validation, and the difference is within noise.",
    ),
)
SECTIONS = (
    (
        "The study",
        "The problem, the data, and each method explained in twelve steps: objective, constraints, "
        "scenarios, how it is solved, a real decision, what it gave.",
        (
            ("methods", "The seven methods"),
            ("workflow", "How the study was run"),
            ("practice", "Real-world use"),
        ),
    ),
    (
        "Results",
        "The saved results of the study: performance, costs, risk and limits, books, the value of "
        "stochastic programming, the algorithms, and how far the ranking can be trusted.",
        (
            ("scoreboard", "Scoreboard"),
            ("stochastic", "Stochastic programming"),
            ("reliability", "Reliability"),
        ),
    ),
    (
        "Lab",
        "The models of the study with your own settings: one real week, or a whole backtest if you have "
        "the market data. And the 18 backtests that the study ran with other settings.",
        (
            ("decision", "Decision lab"),
            ("variants", "Saved variants"),
            ("backtests", "Backtest lab"),
        ),
    ),
)
COLUMNS = {
    "method": (None, "Method", ""),
    "return_v": (".1%", "Return, val.", "Net return per year, 2013–2019, after all trading costs"),
    "return_t": (".1%", "Return, test", "Net return per year, 2020–2026, after all trading costs"),
    "sharpe_v": (
        ".2f",
        "Sharpe, val.",
        "Mean weekly return over cash divided by its deviation, per year",
    ),
    "sharpe_t": (".2f", "Sharpe, test", "The same on the test years"),
    "breach_t": (".0%", "Above a limit, test", "Share of the test weeks that start above a risk limit"),
}


def render() -> None:
    page = parts.page(content.STUDY_TITLE, INTRO)
    with st.container(horizontal=True, gap="large"):
        for name, value in FUND:
            st.metric(t(name), known(value).replace("$", "\\$"), width="content")
    page.say(
        "**In four sentences.** The forecasts are weak, and no model repairs a weak forecast. Many "
        "scenarios are worth more than their average only when the objective or the constraints react to "
        "the spread of the outcomes. Methods that look at the risk of next week need far fewer forced "
        "sales, but a covariance matrix does this as well as scenarios. After costs, no method is clearly "
        "ahead: the study counts this as a valid answer."
    )

    st.subheader(t("Four questions, four answers"))
    for i, (question, answer) in enumerate(ANSWERS, 1):
        page.say(f"**{i}. {t(question)}** {t(answer)}")

    st.subheader(t("The seven methods side by side"))
    page.say(
        "Settings were chosen on 2013–2019 (*validation*) and frozen before the *test* years were used. "
        "Cash earned «cash_v» and «cash_t» per year."
    )
    formats = {c: fmt for c, (fmt, _, _) in COLUMNS.items() if fmt}
    names = {c: (title, meaning or None) for c, (_, title, meaning) in COLUMNS.items()}
    st.caption(" · ".join(f"**{m}** {known(NAMES[m])}" for m in METHODS))
    show.table(_board(page), "overview", formats, names)

    st.subheader(t("Where to go"))
    for cell, (name, text, pages) in zip(st.columns(3), SECTIONS, strict=True):
        with cell.container(border=True, height="stretch"):
            st.markdown(f"**{t(name)}**")
            st.markdown(t(text))
            for path, label in pages:
                links.to(path, label)


def _board(page: parts.Page) -> pd.DataFrame:
    val, test = (saved.final_runs(page.results, p) for p in ("validation", "test"))
    return pd.DataFrame(
        {
            "method": list(METHODS),
            "return_v": val.net_annual_return.loc[list(METHODS)].to_numpy(),
            "return_t": test.net_annual_return.loc[list(METHODS)].to_numpy(),
            "sharpe_v": val.sharpe.loc[list(METHODS)].to_numpy(),
            "sharpe_t": test.sharpe.loc[list(METHODS)].to_numpy(),
            "breach_t": test.breach_freq.loc[list(METHODS)].to_numpy(),
        }
    )
