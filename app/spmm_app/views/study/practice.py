"""Real-world use: what a fund would do with this study, what it would add, and when it would stop."""

from __future__ import annotations

from dataclasses import dataclass

import streamlit as st

from ...content.cards.card import Code
from ...content.language import t
from ...services import quoted
from .. import links
from . import parts

QUESTION = """
*A fund wants to use one of these methods with real money. What does a week look like, what is missing here,
how should the results be read first, and when must the model be switched off?*
"""


@dataclass(frozen=True)
class Step:
    name: str
    owner: str
    study: str  # what the study does
    firm: str  # what a firm adds


IDEA = """
A model of this kind is one tool in a chain. It takes forecasts, a risk model, costs and limits, and proposes
a book. People and other systems check the inputs before it, and the trades after it. The study covers steps 2
to 5 and step 9 below; the rest is what separates a backtest from a fund.
"""
STEPS = (
    Step(
        "Check the data",
        "Data team",
        "Jumps, missing days and contract changes are repaired once, on frozen files (`data/panel.py`).",
        "Data bought with the date on which each value became known; prices of each futures contract; "
        "checks every day that stop the run when they fail.",
    ),
    Step(
        "Signals and risk model",
        "Research",
        "Five sleeves, one forecast, volatilities and correlations (`signals.py`, `risk.py`).",
        "More and better signals: the forecast is the weak point of this study. A risk model with factors, "
        "tested on its own.",
    ),
    Step(
        "Scenarios",
        "Research, risk",
        "Past weeks rescaled to today (`scenarios.py`).",
        "Scenarios written by the risk team: a crash, a jump of rates, a currency that breaks its peg. The "
        "past does not hold every bad week.",
    ),
    Step(
        "Optimization",
        "Portfolio manager",
        "One of the seven methods, solved in seconds (`models/`).",
        "A time limit and a plan for the day when the solver fails: keep the old book and only reduce risk.",
    ),
    Step(
        "Checks before trading",
        "Risk, independent of the manager",
        "The 24 limits, inside the model (`limits.py`).",
        "The same limits computed by another system, with the margins of the broker. Limits on the size of "
        "an order. Shares to borrow found before each short sale.",
    ),
    Step(
        "Review",
        "Portfolio manager",
        "Not covered.",
        "A person reads the largest trades and the reason for each one. A change by hand is allowed, "
        "written down, and its result is measured later.",
    ),
    Step(
        "Execution",
        "Trading desk",
        "One trade at the next close, with a cost formula (`costs.py`).",
        "Orders cut into pieces over the day; futures moved to the next contract as one spread trade; each "
        "price compared with the price at the moment of the decision.",
    ),
    Step(
        "Reconciliation",
        "Operations",
        "Accounts that add up every day (`backtest.py`).",
        "Positions and cash compared with those of the broker every morning; daily payments on futures; "
        "margin calls.",
    ),
    Step(
        "Attribution",
        "Research, risk",
        "Gain by instrument, by sleeve and by cost (`metrics.py`).",
        "Which part comes from the forecast, which from the risk model, which from costs: the parts to "
        "improve or to drop.",
    ),
    Step(
        "Monitoring",
        "Risk",
        "A log of every trial and a locked test period.",
        "Alarms on the rules at the end of this page; a review of the model by people who did not build "
        "it; a new version only after the same tests.",
    ),
)
READ = """
Four statements to make before any money is at stake. Each number comes from the saved results or the report.

1. **No method is shown to earn more than cash.** «ratios_above» of the «ratios» Sharpe ratios is shown to be
   above zero at the 95% level. With seven years of weeks, the error of such a ratio is about «se_v»: a true
   ratio must be near «detect_v» to be told from zero in four cases out of five.
2. **The bottleneck is the forecast.** Every method treats it as known. The gain that it promises for a week
   is «gain_low» to «gain_high» of the weekly volatility of the book, while costs take «cost_low» to
   «cost_high» of the NAV per year. A better forecast, or fewer trades, would change more than a better
   optimizer.
3. **What holds in both periods.** SP behaves like B2, the model of the average week. The methods that look at
   the risk of next week (B3, CC, SP-CVaR, SP-MS) start fewer weeks above a limit: at most «calm_v» of the
   weeks in validation and «calm_t» in the test, against «rough_low_v» to «rough_high_v» and «rough_low_t» to
   «rough_high_t» for the others. Fewer forced sales are a real gain in control, although they save at most
   «forced_saving» bp per year here, because these markets are very liquid.
4. **What does not hold.** "CC is ahead" rests on two years, 2020 and 2025. In validation B3 was ahead of it.
   The p-value of its difference with B3 in the test is «p_cc_b3»; after the correction for «pairs_of_methods»
   pairs of methods, the smallest p-value of all is «p_smallest».
"""
CHOICE = (
    (
        "A few liquid instruments, weekly decisions",
        "B3",
        "One covariance matrix, solved in an instant, easy to explain. Here it controls the risk as well "
        "as the stochastic models.",
    ),
    (
        "Limits that must hold with a stated probability",
        "CC",
        "The language of a risk committee: *at most 1 week in 100*. Check the promise against what really "
        "happened: here a limit broke in «cc_broke_v» of the weeks in validation and in «cc_broke_t» of "
        "those of the test.",
    ),
    (
        "Selling is expensive: credit, small companies, property, private assets",
        "SP or SP-CVaR",
        "Recourse is worth something when a correction later costs more than caution now. In this study "
        "corrections are cheap.",
    ),
    (
        "Payments due in the future: pensions, insurance, power or water reservoirs",
        "A multistage model",
        "The decision of today changes what is possible in later periods. This is where such models have "
        "their record.",
    ),
    (
        "No forecast that pays for its costs",
        "None",
        "No optimizer repairs this. The work to do is on the signals.",
    ),
)
CHOICE_SOURCE = """
For the fourth case, see @Carino1994 for an insurer, @Dantzig1993 for asset allocation and @Pereira1991 for
water reservoirs.
"""
BEFORE = """
**Before any capital**

- Run it again with costs two and three times as high, and with the real spreads and margins of a broker.
- Add stress weeks: 2008, 2011, and invented ones. Validation holds only a few.
- Try a larger fund: the trade caps shrink its book, and each dollar pays more impact: it grows with
  the square root of the trade.
- Trade on paper for some months. Compare each cost with the cost model, not the return with the backtest:
  costs can be measured in weeks, a return needs years.
- Start with a small part of the capital and a loss agreed in advance, then increase in steps.
"""
STOP = (
    (
        "At once",
        "A data check fails, the solver does not finish, or the book of the broker differs from the book "
        "of the model. Keep the old book and only reduce risk.",
    ),
    (
        "Within weeks",
        "Limits break, or losses exceed the VaR, far more often than promised: the scenarios are too calm. "
        "Or costs are more than twice those of the model.",
    ),
    (
        "Agreed in advance",
        "The loss since the start reaches a level fixed before the start. The decision is then not taken "
        "in the middle of a crisis.",
    ),
)
STOP_NOTE = """
A low Sharpe ratio over a few months is **not** on the list. Its error is several times larger than the ratio
itself, so it would stop a good model as often as a bad one. The reasons to stop are things that can be
measured quickly: data, limits, costs, losses.
"""
NOTICE = """
This page describes how such work is organized. It is not advice to invest, and the results of this study do
not support an investment.
"""


def render() -> None:
    results = parts.wiring.results()
    page = parts.page("Real-world use", QUESTION, quoted.honest(results))

    st.subheader(t("One week on a desk"))
    page.say(IDEA)
    parts.boxes(
        [
            (
                f"**{i}. {t(s.name)}**  \n{t(s.owner)}",
                t("*In this study.* {study}", study=s.study),
                t("*A firm adds.* {firm}", firm=s.firm),
            )
            for i, s in enumerate(STEPS, 1)
        ],
        (3, 4, 6),
    )

    st.subheader(t("How to read the results before any money"))
    page.say(READ)

    st.subheader(t("Which kind of model for which problem?"))
    parts.boxes([(f"*{t(a)}*", f"**{t(b)}**", page.written(c)) for a, b, c in CHOICE], (5, 3, 7))
    page.say(CHOICE_SOURCE)

    st.subheader(t("From a backtest to real trades"))
    page.say(BEFORE)

    st.subheader(t("When to switch the model off"))
    parts.moments(STOP)
    page.say(STOP_NOTE)
    page.say(NOTICE)
    links.to("reliability", "Reliability: the evidence")
    parts.code(
        (
            Code("limits, computed outside the models", "src/spmm/limits.py", "build_limits"),
            Code("costs, by part", "src/spmm/costs.py", "realized_cost_parts"),
            Code("gain by instrument and by sleeve", "src/spmm/metrics.py", "strategy_contributions"),
        )
    )
