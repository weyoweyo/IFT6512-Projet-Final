"""Measures: what each number of the results means, how it is computed, and what it cannot tell."""

from __future__ import annotations

import numpy as np
import streamlit as st

from ...charts import figures, lessons
from ...content.cards.card import Code, Reading
from ...content.language import t
from ...content.methods import METHODS
from ...services import decisions
from ...services import lessons as teaching
from ...services.words import number, percent
from .. import links, show
from . import parts

QUESTION = """
*What do the numbers of the results mean, and what can they not tell?*

$R_w$ is the return of the fund in week $w$ after all trading costs, $e_w$ the same minus the return of cash,
$n$ the number of weeks, NAV the value of the fund. One **basis point** (bp) is 0.01%.
"""
EARNED = (
    Reading(
        r"\Bigl(\prod_{w=1}^n(1+R_w)\Bigr)^{52/n}-1",
        "**Net return per year.** The constant yearly return that gives the same final value. Compare it "
        "with cash, which earned «cash_v» in validation and «cash_t» in the test: a positive return is not "
        "yet a success.",
    ),
    Reading(
        r"\sqrt{52}\;\mathrm{sd}(R_w)",
        "**Volatility.** How much the weekly returns vary, per year. It counts good and bad surprises alike.",
    ),
    Reading(
        r"\mathrm{SR}=\sqrt{52}\;\frac{\bar e}{\mathrm{sd}(e_w)}",
        "**Sharpe ratio.** Return over cash per unit of risk, per year. It does not depend on the "
        "leverage, so books of different sizes can be compared. It says nothing about rare crashes, and "
        "over a few years its error is large.",
    ),
    Reading(
        r"\max_w\Bigl(1-\frac{\mathrm{NAV}_w}{\max_{v\le w}\mathrm{NAV}_v}\Bigr)",
        "**Largest fall from a peak** (*maximum drawdown*). The worst loss of an investor who entered at "
        "the worst moment. It is one event of one history: another history would give another number.",
    ),
)
TAIL = (
    Reading(
        r"\mathrm{VaR}_\beta",
        "**Value at risk.** The loss that is not exceeded with probability $\\beta$. With $\\beta$ = "
        "«beta», one week out of 20 is worse. It does not say how much worse.",
    ),
    Reading(
        r"\mathrm{CVaR}_\beta=\min_\eta\Bigl\{\eta+\frac{1}{1-\beta}\,\mathbb{E}\bigl[(\ell-\eta)^+\bigr]\Bigr\}",
        "**Conditional value at risk.** The mean loss in the worst $1-\\beta$ of the cases. This formula "
        "[@Rockafellar2000] turns it into a linear program: the $\\eta$ that gives the minimum is the VaR.",
    ),
)
TRADING = (
    Reading(
        r"\frac{52}{n}\sum_w\sum_i\lvert\text{trade}_{i,w}\rvert",
        "**Turnover.** All buys and sells of a year, in multiples of the NAV. High turnover needs a strong "
        "forecast to pay for its costs.",
    ),
    Reading(
        r"\sum_i\omega_i\lvert x_i\rvert\le4",
        "**Leverage.** The sum of all positions, long and short, each one weighted by its volatility "
        "divided by 15%.",
    ),
    Reading(
        r"\frac1n\#\Bigl\{w:\max_\ell\,(B^+x^++B^-x^-)_\ell>1\Bigr\}",
        "**Weeks that start above a limit.** The book of last week breaks a limit when the new decision "
        "begins, so the fund must sell first. This is the *forced selling* that the study is about. The "
        "size of the excess matters too: 0.1% above a limit is not a crisis.",
    ),
    Reading(
        "",
        "**Breaches as the model sees them.** CC promises that a limit breaks with probability at most "
        "$\\varepsilon$. This promise is checked with the rule of the model itself, where a rise of "
        "volatility tightens the leverage limit only.",
    ),
)
STOCHASTIC = (
    Reading(
        r"\mathrm{WS}",
        "***Wait and see.*** The mean cost if the week were known before deciding. Nobody can do this.",
    ),
    Reading(
        r"\mathrm{RP}",
        "***Recourse problem.*** The cost of the decision made with all scenarios: the stochastic program.",
    ),
    Reading(
        r"\mathrm{EEV}",
        "***Mean-value decision.*** The cost, over all scenarios, of the decision made for the average week.",
    ),
    Reading(
        r"\mathrm{VSS}=\mathrm{EEV}-\mathrm{RP}\ge0",
        "**Value of the stochastic solution.** What is lost by planning for the average week. Zero means "
        "that the average was enough.",
    ),
    Reading(
        r"\mathrm{EVPI}=\mathrm{RP}-\mathrm{WS}\ge0",
        "**Expected value of perfect information.** The most that a perfect forecast would be worth. It is "
        "large in every market and is not a target.",
    ),
)
STATISTICS = """
- **Standard error of a Sharpe ratio**: about $1/\\sqrt{\\text{years}}$, so 0.38 for seven years. The app
  computes it with a correction for returns that depend on the weeks before.
- **p-value of a difference**: how often two equally good methods would give a difference at least this large.
  A small value is a hint; it is not the probability that one method is better.
- **Corrected p-value**: with 21 pairs of methods, some small p-values appear by luck. The correction
  multiplies each one by 21.
- **In-sample**: validation chose the settings, so its results flatter the methods. Only the test years are a
  fair check, and they are one history.
"""
HAND = """
**By hand.** Five equally likely losses: 1, 2, 3, 4 and 10. At the 80% level the VaR is «hand_var» and the
CVaR is «hand_cvar», the mean of the worst fifth. At 60% they are «hand_var60» and «hand_cvar60», the mean of
4 and 10.
"""
CASE = np.array([1.0, 2.0, 3.0, 4.0, 10.0])


def render() -> None:
    page = parts.page("Measures", QUESTION, _by_hand())
    for title, rows in (("What was earned, and how smoothly", EARNED), ("Bad weeks", TAIL)):
        st.subheader(t(title))
        parts.readings([Reading(r.tex, page.written(r.says)) for r in rows])
    page.say(HAND)
    _tail(page)
    for title, rows in (("Trading and limits", TRADING), ("The value of thinking in scenarios", STOCHASTIC)):
        st.subheader(t(title))
        parts.readings([Reading(r.tex, page.written(r.says)) for r in rows])
    _information(page)
    st.subheader(t("How sure is a number?"))
    page.say(STATISTICS)
    links.to("reliability", "Reliability: the seven methods")
    parts.code(
        (
            Code("the measures of a run", "src/spmm/metrics.py", "measures"),
            Code("the test of a difference", "src/spmm/metrics.py", "sharpe_difference_test"),
            Code("VSS and EVPI", "src/spmm/models/twostage.py", "value_of_information"),
        )
    )


def _by_hand() -> dict[str, str]:
    (a, b), (c, d) = decisions.tail(CASE, 0.8), decisions.tail(CASE, 0.6)
    return {"hand_var": number(a), "hand_cvar": number(b), "hand_var60": number(c), "hand_cvar60": number(d)}


def _tail(page: parts.Page) -> None:
    st.markdown(t("##### Try it on a real decision"))
    row = st.container(horizontal=True, gap="medium")
    with row:
        date = parts.week(page.results, "Week")
        method = st.selectbox(
            t("Method"), METHODS, index=METHODS.index("SP"), **show.linked("book_of"), width=130
        )
        level = st.select_slider(
            t("Level β"), (80, 90, 95, 99), value=95, format_func=lambda v: f"{v}%", key="level", width=220
        )
    e = decisions.explain(page.results, date, method)
    if not float(np.ptp(e.loss)) > 0:
        st.info(
            t("{method} holds nothing in that week: every scenario gives the same result.", method=method)
        )
        return
    var, cvar = decisions.tail(e.loss, level / 100)
    show.figure(
        lessons.scenario_losses(
            e.loss,
            e.broken,
            page.p,
            marks=[
                figures.Line(var, t("VaR {level}%:", level=level)),
                figures.Line(cvar, t("CVaR {level}%:", level=level)),
            ],
        ),
        "tail",
        t("Loss of the book of {method} in {count} possible weeks", method=method, count=len(e.loss)),
        t(
            "With β = {level}%, the CVaR is the mean of the worst {tail} of the {count} scenarios: "
            "{cvar} of the NAV. The higher the level, the fewer weeks it rests on.",
            level=level,
            tail=100 - level,
            count=len(e.loss),
            cvar=percent(cvar, 2),
        ),
    )


def _information(page: parts.Page) -> None:
    st.markdown(t("##### The three costs in one week"))
    known = decisions.dates(page.results)
    date = st.session_state.get("week", "2015-08-26").split()[0]
    date = date if date in set(known.date) else "2015-08-26"
    data, gaps = teaching.information(page.results, date)
    vss = "less than 0.01" if gaps["vss"] < 0.01 else number(gaps["vss"], 2)
    show.figure(
        lessons.levels(data, page.p, title="cost of the decision, basis points of NAV", label="Cost, bp"),
        "information",
        t("Decision of {date}, two-stage model without CVaR", date=date),
        t(
            "A cost below zero is a gain. VSS: {vss} bp; planning for the average week loses almost "
            "nothing here. EVPI = {evpi} bp: knowing the week would be worth a lot, but nobody does. "
            "With the CVaR in the objective, ignoring the spread costs {vss_lam} bp.",
            vss=vss,
            evpi=number(gaps["evpi"]),
            vss_lam=number(gaps["vss_lam"], 1),
        ),
    )
