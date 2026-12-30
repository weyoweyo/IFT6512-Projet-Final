"""Stochastic programming: what the experiments of the report say, one at a time."""

from __future__ import annotations

import streamlit as st

from ... import wiring
from ...charts import figures, studies
from ...charts.palette import Palette
from ...content.language import listed, t
from ...ports import Results
from ...services import experiments as ex
from . import parts


def render() -> None:
    st.title(t("Stochastic programming"))
    st.markdown(
        t("What do many possible weeks bring that one average week does not? Six experiments of the report.")
    )
    results = wiring.results()
    name = st.pills(
        t("Experiment"),
        list(EXPERIMENTS),
        default=next(iter(EXPERIMENTS)),
        format_func=t,
        required=True,
        **parts.linked("experiment"),
        wrap=True,
    )
    p = parts.validation_only(results)
    EXPERIMENTS[name](results, p)


def _question(text: str) -> None:
    st.subheader(t(text))


# ------------------------------------------------------------------------------ chance constraint
def _chance(results: Results, p: Palette) -> None:
    f = ex.chance_facts(results)
    _question("Does a limit on the probability of a breach hold, and what does it cost?")
    st.markdown(
        t(
            "The chance-constrained model sees {scenarios} possible weeks and may break a limit in a "
            "share ε of them. Form A counts the broken weeks with binary variables. Form B replaces "
            "the count by a CVaR, which is safer and faster. Both choose a book on {dates} dates, "
            "and each book is then judged on all the scenarios of its date, most of which the model "
            "has not seen.",
            scenarios=f["scenarios"],
            dates=f["dates"],
        )
    )
    a, b = f["dates_above"]["A"], f["dates_above"]["B"]
    parts.answer(
        t(
            "Without the constraint, the book breaks a limit with probability {calm:.0%} on "
            "calm dates and {stress:.0%} on stress dates. Both forms bring it below ε on "
            "average, but not on every date: Form A is above ε on {a_0}, {a_1} and {a_2} of the "
            "{dates} dates (ε = 1%, 5%, 10%), Form B on {b_0}, {b_1} and {b_2}. The constraint is "
            "cheap: at most {cost:.1f} bp of the NAV per week on average. Form A "
            "takes {fastest_a:.1f} to {slowest_a:.1f} seconds, Form B about {seconds_b:.2f}. "
            "The study keeps Form A with ε = 1%.",
            calm=f["plain"]["calm"],
            stress=f["plain"]["stress"],
            a_0=a[0],
            a_1=a[1],
            a_2=a[2],
            dates=f["dates"],
            b_0=b[0],
            b_1=b[1],
            b_2=b[2],
            cost=f["largest_mean_cost_bp"],
            fastest_a=f["seconds"]["A"][0],
            slowest_a=f["seconds"]["A"][1],
            seconds_b=f["seconds"]["B"][1],
        )
    )
    rows = ex.chance_rows(results)
    fig = studies.strips(
        rows,
        p,
        rows=sorted(set(rows.row), key=lambda r: (r[0], int(r.split("= ")[1][:-1]))),
        order=ex.KINDS,
        title="probability of a breach",
        label="Breach probability",
        fmt=".2%",
        axis_format=".0%",
        what="Model",
        each="Date",
        marks=ex.chance_targets(results),
        mark_name="Target ε",
    )
    parts.figure(
        fig,
        "chance_breach",
        "Probability of a breach, judged on all scenarios",
        "One dot per date. The black mark is the target ε: a dot on its right breaks the promise.",
    )
    fig = studies.frontier(
        ex.chance_frontier(results),
        p,
        order=list(ex.FORMS.values()),
        x_title="mean probability of a breach",
        title="mean cost, bp of NAV per week",
        x_label="Probability of a breach",
        label="Cost of the constraint (bp)",
        x_fmt=".1%",
        fmt=".2f",
        point="ε",
        zero=True,
        below=(ex.FORMS["A"],),
    )
    parts.figure(
        fig,
        "chance_cost",
        "The price of safety",
        "Means over the 24 dates. The cost is the loss of the model's own objective compared with no "
        "constraint.",
    )


# ------------------------------------------------------------------------------ sample size
def _sample(results: Results, p: Palette) -> None:
    f = ex.sample_facts(results)
    _question("How many scenarios does the two-stage model need?")
    st.markdown(
        t(
            "A model that sees a sample of N possible weeks fits its book to that sample. Here the right "
            "answer is an empty book (λ = 0.05, starting from cash), so its true cost is zero, and "
            "everything else is an effect of the sample. A mean-matched sample is shifted so that its mean "
            "is exactly the forecast."
        )
    )
    parts.answer(
        parts.minus(
            t(
                "With a plain sample of {size} weeks, the model reports {reports_100:.1f} bp, a "
                "gain that does not exist, and its book really costs {costs_100:.0f} bp. This is the "
                "optimism of sample average approximation; it is still {reports_500:.1f} bp at N = "
                "500. With a mean-matched sample the error is zero at every N, so the study uses N = "
                "{chosen}, mean-matched. The test says little about N when the right book is not "
                "empty.",
                size=f["sizes"][0],
                reports_100=f["reports"][100],
                costs_100=f["costs"][100],
                reports_500=f["reports"][500],
                chosen=f["chosen"],
            )
        )
    )
    fig = studies.curves(
        ex.sample_size(results),
        p,
        x="N",
        order=(ex.PLAIN_SEES, ex.PLAIN_COSTS, ex.MATCHED),
        x_title="number of scenarios N",
        title="bp of NAV per week",
        label="Reported and real cost",
        fmt=".1f",
        axis_format=".0f",
        x_log=True,
        x_values=f["sizes"],
        points=True,
    )
    parts.figure(
        fig,
        "sample_size",
        "What the model reports and what its book costs",
        "Means over 24 dates and 20 samples per size. Below zero is a gain.",
    )
    fig = studies.curves(
        ex.sample_time(results),
        p,
        x="N",
        order=("plain sample", "mean-matched sample"),
        x_title="number of scenarios N",
        title="seconds, log scale",
        label="Time to solve",
        fmt=".2f",
        axis_format="~g",
        x_log=True,
        x_values=f["sizes"],
        y_scale="log",
        points=True,
        height=260,
    )
    parts.figure(fig, "sample_time", "Time to solve one week", "Mean time of the linear program.")


# ------------------------------------------------------------------------------ value of scenarios
def _value(results: Results, p: Palette) -> None:
    f = ex.value_facts(results)
    _question("Are many possible weeks better than their average?")
    st.markdown(
        t(
            "The **value of the stochastic solution** (VSS) is what is lost by planning for the average week "
            "instead of all possible weeks. The **expected value of perfect information** (EVPI) is what it "
            "would be worth to know next week in advance."
        )
    )
    low, high = f["vss_lam_range"]
    parts.answer(
        t(
            "When the model only cares about the average gain (λ = 0), the VSS is almost zero: it is "
            "above 0.01 bp in only {vss_share_above:.0%} of the weeks. The loss is linear in the "
            "returns, and only forced trades, which are cheap, break this. So the two-stage model SP "
            "and the mean-value model B2 are almost the same: their weekly returns have a "
            "correlation of {correlation:.3f}. With a CVaR term (λ = 0.05) the spread of the "
            "outcomes counts, and ignoring it costs {vss_lam_mean:.0f} bp per week on average "
            "({low:.0f} to {high:.0f} bp in 90% of the weeks), measured in the model's own "
            "objective. The EVPI is about {evpi_mean:.0f} bp per week: a bound that no forecast can "
            "reach.",
            vss_share_above=f["vss_share_above"],
            correlation=f["correlation"],
            vss_lam_mean=f["vss_lam_mean"],
            low=low,
            high=high,
            evpi_mean=round(f["evpi_mean"], -1),
        )
    )
    data = ex.value_over_time(results)
    fig = studies.curves(
        data,
        p,
        x="date",
        order=("average gain only (λ = 0)", "with the CVaR term (λ = 0.05)"),
        x_title=None,
        title="VSS, bp of NAV per week",
        label="Value of the stochastic solution",
        fmt=".2f",
        axis_format=".0f",
    )
    parts.figure(
        fig,
        "vss",
        "Value of the stochastic solution, week by week",
        t(
            "{weeks} validation weeks, each from the book that SP holds. The blue line lies on zero.",
            weeks=f["weeks"],
        ),
    )
    fig = studies.curves(
        ex.information_over_time(results),
        p,
        x="date",
        order=("EVPI",),
        x_title=None,
        title="EVPI, bp of NAV per week",
        label="Expected value of perfect information",
        fmt=".0f",
        height=240,
    )
    parts.figure(
        fig,
        "evpi",
        "Expected value of perfect information",
        "On its own chart, since its scale is fifty times larger.",
    )
    st.markdown(t("##### Does a larger fund change this?"))
    st.caption(
        t(
            "Means over the 24 dates, λ = 0. A larger fund trades a smaller share of its NAV in a day, so "
            "its book is smaller and further from the limits. Forced trades: share of the scenarios in "
            "which the book must trade after the week."
        )
    )
    parts.table(
        ex.value_by_size(results),
        "vss_by_size",
        {"vss": ".4f", "evpi": ".0f", "forced": ".0%"},
        {
            "fund": ("Fund size", ""),
            "dates": ("Dates", ""),
            "vss": ("VSS (bp)", "Value of the stochastic solution"),
            "evpi": ("EVPI (bp)", "Expected value of perfect information"),
            "forced": ("Forced trades", "Share of scenarios with a forced trade"),
        },
    )


# ------------------------------------------------------------------------------ risk aversion
def _aversion(results: Results, p: Palette) -> None:
    f = ex.aversion_facts(results)
    vol, lev = f["volatility"], f["leverage_by_year"]
    _question("What does the weight on bad weeks change?")
    st.markdown(
        t(
            "The two-stage model minimizes the expected loss plus λ times the CVaR, the mean loss of the "
            "worst 5% of weeks. Ten validation backtests: five values of λ, with and without the possibility "
            "to plan forced trades."
        )
    )
    empty = listed((f"{v:g}" for v in f["always_empty"]), " and ")
    parts.answer(
        t(
            "Volatility falls from {vol_0:.0%} (λ = 0) to {vol_02:.0%} (λ = 0.02) and "
            "{vol_05:.1%} (λ = 0.05), and at λ = {empty} the book is empty in every week. This is "
            "not a smooth scale: starting from cash, twice the book has twice the gain, twice the "
            "cost and twice the CVaR, so λ says whether to open a book and not how large. With λ = "
            "0.05 the book was opened early in the period and then mostly left to shrink: its mean "
            "leverage was {lev_2013:.1f} in 2013 and {lev_2019:.1f} in 2019. Planning the forced "
            "trades did not help, because they are cheap.",
            vol_0=vol[0.0],
            vol_02=vol[0.02],
            vol_05=vol[0.05],
            empty=empty,
            lev_2013=lev[2013],
            lev_2019=lev[2019],
        )
    )
    fig = studies.frontier(
        ex.risk_and_return(results),
        p,
        order=list(ex.RECOURSE.values()),
        x_title="weekly CVaR 95%",
        title="net return per year",
        x_label="Weekly CVaR",
        label="Net return per year",
        x_fmt=".0%",
        fmt=".1%",
        point="λ",
        below=(ex.RECOURSE["with"],),
    )
    parts.figure(
        fig,
        "risk_aversion",
        "Return against risk",
        "One dot per backtest. The empty books lie on the return of cash.",
    )
    fig = studies.curves(
        ex.leverage_by_aversion(results),
        p,
        x="date",
        order=[f"λ = {v}" for v in ("0", "0.02", "0.05", "0.1", "0.2")],
        x_title=None,
        title="leverage",
        label="Leverage by CVaR weight",
        axis_format=".0f",
        colours=p.steps,
    )
    parts.figure(
        fig,
        "leverage_by_lambda",
        "Leverage over time",
        "With planned forced trades. The lines of λ = 0.1 and 0.2 lie on zero.",
    )
    st.markdown(t("##### The ten backtests"))
    parts.table(
        ex.aversion_table(results),
        "risk_aversion_backtests",
        {
            "return": ".1%",
            "volatility": ".1%",
            "sharpe": ".2f",
            "cvar": ".1%",
            "weeks_empty": ".0%",
            "lam": ".2f",
        },
        {
            "series": ("Forced trades", ""),
            "lam": ("λ", "Weight of the CVaR"),
            "return": ("Return", "Net return per year"),
            "volatility": ("Volatility", ""),
            "sharpe": ("Sharpe", "Not defined for a book that is empty every week"),
            "cvar": ("Weekly CVaR", "Mean loss of the worst 5% of weeks"),
            "weeks_empty": ("Weeks empty", "Share of the weeks without any position"),
        },
    )


# ------------------------------------------------------------------------------ number of stages
def _stages(results: Results, p: Palette) -> None:
    f = ex.stages_facts(results)
    used = f["used"]
    _question("Does planning several weeks ahead help?")
    st.markdown(
        t(
            "The multistage model moves money between the five trading rules and cash over H weeks. "
            "It ran alone, week by week, for four horizons and four CVaR weights: {settings} "
            "validation runs.",
            settings=f["settings"],
        )
    )
    parts.answer(
        parts.minus(
            t(
                "With one stage and a positive CVaR weight the model always holds cash. Longer "
                "horizons take risk more often, but the risk was not rewarded: {never_left_cash} of "
                "the {settings} settings never left cash, and the other {lost_against_cash} lost "
                "against it. The score chose H = {H} and λ = {lam_ms:g}, and even this was partly "
                "luck: H = 3 scored better in {other_draws_where_3_beats_4} of {other_draws} other "
                "draws of the trees. The model expected {expected:.1f} bp per week over cash and "
                "made {realized:.1f}. It does not see the trading costs inside the rules, "
                "{costs:.1f} bp per week; once each forecast is reduced by them, it holds only cash.",
                never_left_cash=f["never_left_cash"],
                settings=f["settings"],
                lost_against_cash=f["lost_against_cash"],
                H=f["H"],
                lam_ms=f["lam_ms"],
                other_draws_where_3_beats_4=f["other_draws_where_3_beats_4"],
                other_draws=f["other_draws"],
                expected=used["expected"],
                realized=used["realized"],
                costs=used["costs"],
            )
        )
    )
    rows, columns = [f"H = {h}" for h in (1, 2, 3, 4)], [f"λ = {v}" for v in ("0", "0.01", "0.02", "0.05")]
    chosen = (f"H = {f['H']}", f"λ = {f['lam_ms']:g}")
    cells = st.columns(2, gap="large")
    for cell, column, title, read in (
        (
            cells[0],
            "cash_share",
            "Weeks all in cash",
            "Share of the weeks in which the model holds only cash.",
        ),
        (cells[1], "volatility", "Volatility per year", "How much risk the model takes, over all weeks."),
    ):
        fig = figures.heat(
            ex.stages(results, column),
            p,
            row="stages",
            column="λ",
            rows=rows,
            columns=columns,
            label=title,
            fmt=".0%",
            diverging=False,
            marked=chosen,
        )
        with cell:
            parts.figure(
                fig,
                f"stages_{column}",
                title,
                t("{read} The frame marks the chosen setting.", read=read),
            )
    st.markdown(t("##### Expected and realized, for five draws of the trees"))
    st.caption(
        t(
            "Model 3 alone at its chosen setting, bp of its wealth per week over cash. The costs are those "
            "of trading inside the five rules, which the model does not see."
        )
    )
    parts.table(
        ex.stages_table(results),
        "stages_draws",
        {"expected": ".1f", "realized": ".1f", "costs": ".1f"},
        {
            "draw": ("Draw", "Which random numbers built the trees"),
            "expected": ("Expected (bp)", "Mean gain that the model promises"),
            "realized": ("Realized (bp)", "Mean gain of the backtest"),
            "costs": ("Costs left out (bp)", "Trading costs inside the rules"),
        },
    )


# ------------------------------------------------------------------------------ trees
def _trees(results: Results, p: Palette) -> None:
    f = ex.tree_facts(results)
    _question("Is the advice of the tree stable, or does it depend on the random draw?")
    st.markdown(
        t(
            "A good scenario tree gives the same first decision when it is built again with other "
            "random numbers. {trees} trees were built on each of {dates} dates.",
            trees=f["trees"],
            dates=f["dates"],
        )
    )
    parts.answer(
        t(
            "At H = 3 and λ = 0.05 the test says nothing: {cash_at_selected} of the "
            "{built_at_selected} trees hold only cash. Without the CVaR term (λ = 0) the trees "
            "agree: on {one_sleeve_dates} dates all of them put the money in the same single rule, "
            "and on the other {cash_dates} all hold cash. But at the setting that SP-MS uses (H = 4, "
            "λ = 0.05) the advice is **not** stable: on {mixed_dates} of the {dates} dates some "
            "trees hold only cash while others ask for a leverage of up to {largest:.0f}.",
            cash_at_selected=f["cash_at_selected"],
            built_at_selected=f["built_at_selected"],
            one_sleeve_dates=f["one_sleeve_dates"],
            cash_dates=f["cash_dates"],
            mixed_dates=f["mixed_dates"],
            dates=f["dates"],
            largest=f["largest"],
        )
    )
    rows = ex.tree_rows(results)
    fig = studies.strips(
        rows,
        p,
        rows=list(dict.fromkeys(rows.row)),
        order=ex.TREES,
        title="leverage asked for today",
        label="Leverage",
        fmt=".2f",
        axis_format=".0f",
        what="Date",
        each="Tree",
        domain=(-0.1, 4.2),
    )
    parts.figure(
        fig,
        "tree_quality",
        "The first decision of twenty random trees",
        "One dot per tree. Dots in one place: the draw does not matter. Dots apart: it decides.",
    )


EXPERIMENTS = {  # the name is also the value in the address
    "Chance constraint": _chance,
    "Sample size": _sample,
    "Value of scenarios": _value,
    "Risk aversion": _aversion,
    "Number of stages": _stages,
    "Random trees": _trees,
}
