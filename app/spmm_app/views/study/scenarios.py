"""Scenarios: how past weeks become possible next weeks."""

from __future__ import annotations

import streamlit as st

from ...charts import studies
from ...content import formulas
from ...content.cards.card import Code
from ...content.language import t
from ...services import decisions, lessons, quoted
from ...services.words import percent
from .. import show
from . import parts

QUESTION = """
*Nobody knows next week. Where do the possible weeks of the models come from, and how likely is each one?*
"""
IDEA = """
A **scenario** is one complete possible week: a return for each of the 30 instruments, and a number that says
how much markets become nervous. The study does not invent a probability law. It takes real past weeks and
adapts them to today: this is *filtered historical simulation* [@BaroneAdesi1999].
"""
STEPS = (
    (
        "1. Take a past week",
        "Six days in a row: one between decision and trade, then five of holding. All 30 instruments "
        "together, so their real links are kept.",
    ),
    (
        "2. Rescale it",
        "Divide each return by the volatility of its time, multiply by the volatility of today, and let it "
        "react day by day.",
    ),
    ("3. Weight it", "A past week counts more when the VIX was then close to its value of today."),
    (
        "4. Move the center",
        "Shift all scenarios so that their mean is the forecast α. The past gives the spread, the forecast "
        "gives the center.",
    ),
    ("5. Draw a sample", "The models use a few hundred scenarios drawn from this pool."),
)
RESCALE = """
Let $e_{i,d}=r_{i,d}/\\varsigma_{i,d}$ be the return of instrument $i$ on a past day $d$ in units of its
volatility at that time. The scenario starts from today's volatility, $\\varsigma^{(1)}_i=\\varsigma_{i,t+1}$,
and runs through six days, $j=1,\\dots,6$:
"""
RESCALE_READ = """
The first line gives the past day the size of today. The second line updates the volatility with that return,
with the same rule as in the forecast ($\\phi$ = «phi»): one bad day makes the next days larger, as in real
crises. The return of the week is made of days 2 to 6, $r_{d,i}=\\prod_{j=2}^6(1+r^{(j)}_i)-1$, because the
trade takes place one day after the decision.

The **volatility multiplier** $\\sigma_d$ says how much the volatility of the 30 instruments has grown at the
end of the week (1 = unchanged, at most «multiplier_cap»). It matters because the limits count each position
by its volatility.
"""
WEIGHT = """
$\\chi$ is the logarithm of the VIX. The first factor compares the VIX of the past day with that of today; $b$
says how close it must be. The second one lets old weeks fade; $\\tau$ is the age in days at which a week
counts half [@Bertsimas2020; @Kannan2025].
"""
WEIGHT_CHOICE = """
Validation chose $b$ = 0.15 and $\\tau=\\infty$: no fading. This pair gave the most accurate forecasts of the
5% VaR of the book of B1. The choice is weak: the «pairs» pairs tried are within «pairs_apart» of each other,
and even the chosen one is too calm, because «misses» of the weeks, not 5%, were worse than its 5% VaR.
"""
CENTER = """
Without this step an optimizer would trade the past average instead of the forecast. On the 24 stored dates
the weighted mean of the past weeks is «history_mean» bp per instrument on average, and up to «history_max»
bp, while the forecasts are about «forecast_mean» bp. So every scenario is moved by the same amount:
$r_{s,i}\\leftarrow r_{s,i}-\\bar r_i+\\alpha_i$.
"""
SAMPLE = """
The pool grows from «pool_first» scenarios in January 2013 to «pool_last» at the end of 2019. The models draw
$N$ of them, with replacement, and give each one the probability $1/N$. This is the *sample average
approximation* [@Shapiro2021, chapter 5]. In the **mean-matched** sample, the draws are moved once more so
that their mean is exactly $\\alpha$: the sample then has no error in the mean, which is where a linear
objective is most fragile. That is why $N$ = «n» was enough for the two-stage models. Every draw has a fixed
seed, made from the date, the experiment and the number of the draw, so a run can be repeated exactly.
"""
LIMITS_OF_IT = """
**What scenarios cannot do.** They hold no week worse than the past ones, rescaled. They treat the forecast as
if it were known. And a sample of «n» weeks has only five in its worst 5%: this is why SP-CVaR depends on the
draw.
"""
SHOWN = ("ES=F", "ZN=F", "GLD", "USO")  # shares, bonds, gold, oil


def render() -> None:
    results = parts.wiring.results()
    page = parts.page("Scenarios", QUESTION, quoted.scenarios(results))
    page.say(IDEA)
    parts.moments(STEPS)

    st.subheader(t("Rescaling a past week"))
    page.say(RESCALE)
    parts.formula(formulas.FHS)
    page.say(RESCALE_READ)

    st.subheader(t("Weighting it"))
    parts.formula(formulas.KERNEL)
    page.say(WEIGHT)
    vix = st.slider(t("VIX today"), 10, 60, 15, **show.linked("vix"), width=320)
    kernel = lessons.kernel(float(vix))
    order = list(dict.fromkeys(kernel.series))
    show.figure(
        studies.curves(
            kernel,
            page.p,
            x="vix",
            order=order,
            x_title="VIX on the past day (log scale)",
            title="weight, 1 = same VIX as today",
            label="Weight",
            axis_format=".1f",
            x_log=True,
            x_values=[10, 15, 20, 30, 40, 60, 80],
            y_domain=(0.0, 1.05),
            height=300,
        ),
        "kernel",
        t("What a past week counts when the VIX is {vix} today", vix=vix),
        "The narrower the curve, the more the models listen only to weeks that looked like this one. The "
        "study uses b = 0.15.",
    )
    page.say(WEIGHT_CHOICE)

    st.subheader(t("Moving the center"))
    page.say(CENTER)

    st.subheader(t("Drawing a sample"))
    page.say(SAMPLE)
    _sample(page)
    page.say(LIMITS_OF_IT)
    parts.code(
        (
            Code("the six days", "src/spmm/scenarios.py", "fhs_paths"),
            Code("the weights", "src/spmm/scenarios.py", "kernel_weights"),
            Code("the sample", "src/spmm/scenarios.py", "sample"),
        )
    )


def _sample(page: parts.Page) -> None:
    known = decisions.dates(page.results)
    calm, stress = "2014-01-08", "2015-08-26"
    calm = calm if calm in set(known.date) else known.date[known.kind == "calm"].iloc[0]
    data = lessons.sampled(page.results, (calm, stress), SHOWN)
    order = list(dict.fromkeys(data.series))
    calm_sd, stress_sd = data[data.row == "ES=F"].groupby("series").value.std()[order]
    show.figure(
        studies.strips(
            data,
            page.p,
            rows=SHOWN,
            order=order,
            title="return over cash in one week",
            label="Weekly return",
            fmt=".1%",
            axis_format=".0%",
            what="Instrument",
            each="Scenario",
        ),
        "sampled",
        "One hundred possible weeks for four instruments, on two dates",
        t(
            "One dot is one scenario. ES=F: S&P 500 future; ZN=F: 10-year Treasury future; GLD: "
            "gold; USO: oil. On the stress date the standard deviation of the S&P 500 future is "
            "{stress_sd} per week instead of {calm_sd}. Gold keeps one very bad week in its calm "
            "sample: a past shock, rescaled.",
            stress_sd=percent(stress_sd),
            calm_sd=percent(calm_sd),
        ),
    )
