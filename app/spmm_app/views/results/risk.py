"""Risk and limits: how close to the limits, and how bad is a bad week?"""

from __future__ import annotations

import streamlit as st

from ...charts import figures
from ...content.language import listed, t
from ...services import results as saved
from . import parts

WITH_VAR = ("SP", "SP-CVaR", "SP-MS")  # the methods whose scenarios give a predicted VaR


def render() -> None:
    st.title(t("Risk and limits"))
    st.markdown(
        t("How close does each method come to its limits, and are its bad weeks as bad as it expected?")
    )
    c = parts.controls()
    _use_of_limits(c)
    _limits(c)
    _model_against_reality(c)
    _volatility(c)


def _time_chart(c: parts.Choice, data, *, title: str, label: str, fmt: str, **options):
    return figures.lines(
        data,
        "value",
        c.p,
        title=title,
        label=label,
        fmt=fmt,
        highlight=c.highlight,
        window=c.window,
        **options,
    )


def _use_of_limits(c: parts.Choice) -> None:
    st.subheader(t("Use of the two main limits"))
    limit = saved.LEVERAGE_LIMIT
    fig = _time_chart(
        c,
        saved.over_time(c.results, c.period, c.methods, "leverage"),
        title="multiple of NAV",
        label="Risk-weighted leverage",
        fmt=".1f",
        zero=True,
        reference=[figures.Line(limit, t("limit {limit:g}", limit=limit))],
    )
    parts.figure(
        fig,
        f"leverage_{c.period}",
        "Leverage",
        "Sum of all positions, long and short, each weighted by its volatility compared with 15%, as a "
        "multiple of the NAV, after the trades of the week. A book is chosen inside the limit; the market "
        "moves until the trades are done one day later, so it can end slightly above.",
    )
    limit = saved.CAPITAL_LIMIT
    fig = _time_chart(
        c,
        saved.over_time(c.results, c.period, c.methods, "capital"),
        title="share of NAV",
        label="Capital in use",
        fmt=".0%",
        zero=True,
        reference=[figures.Line(limit, t("limit {limit:.0%}", limit=limit))],
    )
    parts.figure(
        fig,
        f"capital_{c.period}",
        "Capital in use",
        "Money tied up by the ETF positions and the futures margins, as a share of the NAV. At least 10% "
        "must stay in cash.",
    )


def _limits(c: parts.Choice) -> None:
    st.subheader(t("Weeks that start above a limit"))
    data = saved.weeks_above_a_limit(c.results, c.period, c.methods)
    fig = figures.bars(
        data,
        c.p,
        title="% of weeks",
        label="Weeks above a limit (%)",
        extra=[
            ("more_than_5pct_above", "Weeks more than 5% above (%)", ".1f"),
            ("mean_excess", "Mean excess when above (% of the limit)", ".1f"),
            ("largest_excess", "Largest excess (% of the limit)", ".0f"),
            ("weeks_with_forced_trades", "Weeks with forced trades", ".0f"),
            ("forced_cost_bp_per_year", "Cost of the forced trades (bp per year)", ".1f"),
        ],
    )
    parts.figure(
        fig,
        f"above_a_limit_{c.period}",
        "How often, and by how much",
        "Prices and volatilities move between two decisions, so a book chosen inside its limits can be "
        "above one a week later; the desk must then sell. The table adds the size of the excess and what "
        "the cheapest trades back to the limits cost.",
    )
    broken = saved.limits_broken(c.results, c.period, c.methods)
    if broken.empty:
        st.info(t("The methods chosen here never start a week above a limit in this period."))
        return
    fig = figures.heat(
        broken,
        c.p,
        row="limit",
        column="method",
        rows=list(dict.fromkeys(broken.limit)),
        columns=list(c.methods),
        label="% of weeks",
        fmt=".1f",
        diverging=False,
    )
    total = len(c.results.facts("universe")["limits"])
    parts.figure(
        fig,
        f"limits_broken_{c.period}",
        "Which limits",
        t(
            "Share of the weeks (%) that start above each limit. Only those of the {total} limits "
            "that at least one method exceeds are listed. One week can count in several rows.",
            total=total,
        ),
    )


def _model_against_reality(c: parts.Choice) -> None:
    st.subheader(t("What the models expected, and what happened"))
    left, right = st.columns(2, gap="large")
    target = 100 * float(c.results.facts("methods")["methods"]["CC"]["eps"])
    with left:
        fig = figures.bars(
            saved.modelled_breach(c.results, c.period, c.methods),
            c.p,
            title="% of weeks",
            label="Weeks with a breach, measured as in CC (%)",
            reference=figures.Line(target, t("target of CC: {target:g}%", target=target)),
        )
        parts.figure(
            fig,
            f"modelled_breach_{c.period}",
            "Breaches, measured as in the chance constraint",
            t(
                "CC lets a limit be broken by the end of the week with a probability of at most "
                "{target:g}%. Here the week that really came replaces its scenarios. The rates above "
                "are higher because in the backtest a rise in volatility also tightens the limits on "
                "net exposure.",
                target=target,
            ),
        )
    shown = [m for m in c.methods if m in WITH_VAR]
    with right:
        if not shown:
            st.info(t("Only SP, SP-CVaR and SP-MS predict a VaR: choose one of them to see the check."))
        else:
            fig = figures.bars(
                saved.var_check(c.results, c.period, shown),
                c.p,
                title="% of weeks",
                label="Weeks with a loss above the predicted VaR (%)",
                reference=figures.Line(5.0, "expected: 5%"),
            )
            parts.figure(
                fig,
                f"var_check_{c.period}",
                "Losses above the predicted VaR",
                "Each two-stage model predicts, with its own scenarios, the loss that 95% of the weeks "
                "should not exceed. More than 5% of weeks above it: the scenarios were too calm.",
            )
    if not shown:
        return
    default = "SP" if "SP" in shown else shown[0]
    method = parts.one_method("var_method", WITH_VAR, default) if len(shown) > 1 else shown[0]
    data = saved.losses_and_var(c.results, c.period, method)
    fig = figures.losses_against_var(data, method, c.p, window=c.window)
    above = int(data.exceeds.sum())
    parts.figure(
        fig,
        f"loss_and_var_{method}_{c.period}",
        t("Weekly losses of {method} against its prediction", method=method),
        t(
            "Line: the VaR predicted when the book was chosen. Dots: the loss of that week over cash "
            "(negative: a gain); {above} of {weeks} are above the line. Seven years hold few such "
            "weeks: {expected:.0f} are expected.",
            above=above,
            weeks=len(data),
            expected=0.05 * len(data),
        ),
    )


def _volatility(c: parts.Choice) -> None:
    st.subheader(t("Volatility over time"))
    fig = _time_chart(
        c,
        saved.rolling_volatility(c.results, c.period, c.methods),
        title="per year",
        label="Volatility, last 52 weeks",
        fmt=".0%",
        zero=True,
    )
    share = saved.weeks_almost_in_cash(c.results, c.period, c.methods)
    idle = [
        t("{method} in {share:.0%} of the weeks", method=m, share=v) for m, v in share.items() if v >= 0.05
    ]
    note = (
        t(
            " Almost no book (leverage below {limit:g}): {idle}.",
            limit=saved.ALMOST_CASH,
            idle=listed(idle),
        )
        if idle
        else ""
    )
    parts.figure(
        fig,
        f"volatility_{c.period}",
        "Volatility of the last 52 weeks",
        t(
            "Standard deviation of the weekly returns of the past year, annualised. The methods have "
            "no common risk target: compare returns with this in mind.{note}",
            note=note,
        ),
    )
