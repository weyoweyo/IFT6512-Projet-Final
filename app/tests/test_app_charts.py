"""The chart rules of memo 19 §3, checked on the Vega-Lite text of every figure, on the real results."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from vega import encodings, nodes

from spmm_app import wiring
from spmm_app.charts import figures, studies
from spmm_app.charts import lab as lab_charts
from spmm_app.charts import lessons as teaching
from spmm_app.charts.palette import DARK, LIGHT, SERIES, blend, contrast, palette, readable_on
from spmm_app.content.methods import METHODS
from spmm_app.services import books, decisions, experiments, lessons, reliability, variants
from spmm_app.services import results as saved
from spmm_app.views.results.algorithms import STATES

RESULTS = wiring.results()
HIGHLIGHT = ("CC", "SP")


def line_figures(period: str, methods, p, **options) -> dict:
    draw = {"p": p, "title": "unit", "label": "Some measure of the run", **options}
    data = {
        "wealth": (saved.wealth(RESULTS, period, methods), {"log": True}),
        "drawdown": (saved.drawdown(RESULTS, period, methods), {"height": 220}),
        "turnover": (saved.rolling_turnover(RESULTS, period, methods), {"zero": True}),
        "costs paid": (saved.cumulative_cost(RESULTS, period, methods), {"zero": True}),
        "leverage": (
            saved.over_time(RESULTS, period, methods, "leverage"),
            {"zero": True, "reference": [figures.Line(4.0, "limit 4")]},
        ),
        "volatility": (saved.rolling_volatility(RESULTS, period, methods), {"zero": True}),
    }
    bands = saved.stress_bands(RESULTS, period)
    return {k: figures.lines(d, "value", bands=bands, **draw, **more) for k, (d, more) in data.items()}


def other_figures(period: str, methods, p) -> dict:
    years = saved.yearly(RESULTS, period, methods)
    parts = saved.cost_parts(RESULTS, period, methods)
    returns = saved.weekly_returns(RESULTS, period, "SP")
    text = {"title": "unit", "label": "Some measure of the run"}
    return {
        "sharpe": figures.dots(saved.sharpe_dots(RESULTS, period, methods), p, domain=(-1.6, 1.6), **text),
        "stress": figures.dots(saved.by_market_state(RESULTS, period, methods, True), p, **text),
        "above": figures.bars(
            saved.weeks_above_a_limit(RESULTS, period, methods),
            p,
            extra=[("mean_excess", "Mean excess", ".1f")],
            reference=figures.Line(5, "five"),
            **text,
        ),
        "years": figures.heat(
            years,
            p,
            row="method",
            column="year",
            rows=[*methods, saved.CASH],
            columns=sorted(set(years.year)),
            label="Some measure of the run",
            fmt=".1%",
            diverging=True,
        ),
        "cost parts": figures.heat(
            parts,
            p,
            row="part",
            column="method",
            rows=[*saved.COST_PARTS.values(), "total"],
            columns=list(methods),
            label="Some measure of the run",
            fmt=".0f",
            diverging=False,
        ),
        "bridge": figures.steps(saved.bridge(RESULTS, period, "SP"), p, **text),
        "histogram": figures.histogram(returns, "SP", p, marks=[figures.Line(-0.05, "VaR")], **text),
        "loss and var": figures.losses_against_var(saved.losses_and_var(RESULTS, period, "SP"), "SP", p),
    }


def book_figures(period: str, method: str, p) -> dict:
    """The figures of the pages on books and on reliability."""
    text = {"title": "unit", "label": "Some measure of the run"}
    blocks = books.book_blocks(RESULTS, period, method)
    return {
        "exposure": studies.areas(
            books.exposure(RESULTS, period, method), p, order=books.classes(RESULTS), **text
        ),
        "allocation": studies.areas(books.allocation(RESULTS, period), p, order=books.SLEEVES, **text),
        "map": studies.book_map(blocks, p, rows=books.tickers(RESULTS), limit=1.0, label="Position"),
        "instruments": studies.ranked(books.instruments(RESULTS, period, method), p, **text),
        "advice": studies.curves(
            books.advice(RESULTS, period),
            p,
            x="date",
            x_title=None,
            order=("cap advised by the tree", "leverage of the book"),
            **text,
        ),
        "pairs": studies.intervals(
            reliability.pairs(RESULTS, period), p, kinds=(reliability.HOLDS, reliability.AWAY), **text
        ),
        "draws": studies.spread(reliability.draws(RESULTS), p, kinds=reliability.DRAWS, **text),
        "order": studies.spread(
            reliability.change_of_order(RESULTS), p, kinds=tuple(reliability.PERIODS.values()), **text
        ),
    }


def experiment_figures(p) -> dict:
    text = {"title": "unit", "label": "Some measure of the model"}
    tree = experiments.tree_names(RESULTS)[0]
    rows = experiments.chance_rows(RESULTS)
    curve = {"p": p, "x_title": "iteration", **text}
    return {
        "chance": studies.strips(
            rows,
            p,
            rows=sorted(set(rows.row)),
            order=experiments.KINDS,
            fmt=".1%",
            what="Model",
            each="Date",
            marks=experiments.chance_targets(RESULTS),
            mark_name="Target",
            **text,
        ),
        "frontier": studies.frontier(
            experiments.chance_frontier(RESULTS),
            p,
            order=list(experiments.FORMS.values()),
            x_title="x",
            x_label="Probability",
            x_fmt=".1%",
            fmt=".2f",
            point="ε",
            **text,
        ),
        "sample size": studies.curves(
            experiments.sample_size(RESULTS),
            x="N",
            x_log=True,
            order=(experiments.PLAIN_SEES, experiments.PLAIN_COSTS, experiments.MATCHED),
            **curve,
        ),
        "hedging": studies.curves(
            experiments.hedging(RESULTS, tree, "stopping"),
            x="iteration",
            y_scale="log",
            order=tuple(experiments.RULES.values()),
            **curve,
        ),
        "leverage": studies.curves(
            experiments.leverage_by_aversion(RESULTS),
            x="date",
            colours=p.steps,
            order=[f"λ = {v}" for v in ("0", "0.02", "0.05", "0.1", "0.2")],
            **curve,
        ),
        "outcomes": studies.outcomes(
            experiments.runs_of_algorithms(RESULTS, "As in the report"),
            p,
            rows=list(experiments.ALGORITHMS.values()),
            columns=experiments.tree_names(RESULTS),
            states=STATES,
        ),
    }


def teaching_figures(p) -> dict:
    """The figures of the pages of the study."""
    text = {"title": "unit", "label": "Some measure of the week"}
    bands = pd.concat([saved.stress_bands(RESULTS, q) for q in ("validation", "test")], ignore_index=True)
    nodes_, links = lessons.small_tree()
    drawn = lessons.sampled(RESULTS, ("2014-01-08", "2015-08-26"), ("ES=F", "GLD"))
    curve, kernel = lessons.cost_curve(RESULTS, "2015-08-26", "EWG", 1e8), lessons.kernel(15.0)
    out = {
        "periods": teaching.periods(lessons.periods(RESULTS), bands, p),
        "tree": teaching.tree(nodes_, links, p, {0: "today", 1: "1 week", 2: "2 weeks", 3: "3 weeks"}),
        "information": teaching.levels(lessons.information(RESULTS, "2015-08-26")[0], p, **text),
        "sampled": studies.strips(
            drawn,
            p,
            rows=("ES=F", "GLD"),
            order=list(dict.fromkeys(drawn.series)),
            fmt=".1%",
            what="Instrument",
            each="Scenario",
            **text,
        ),
        "kernel": studies.curves(
            kernel,
            p,
            x="vix",
            order=list(dict.fromkeys(kernel.series)),
            x_title="VIX",
            x_log=True,
            y_domain=(0.0, 1.05),
            **text,
        ),
        "cost curve": studies.curves(
            curve.data, p, x="trade", order=lessons.COST_SERIES, x_title="trade", **text
        ),
    }
    for method in ("B1", "CC", "SP-CVaR"):
        e = decisions.explain(RESULTS, "2015-08-26", method)
        limit = figures.Line(1.0, "limit")
        var, cvar = decisions.tail(e.loss, 0.95)
        marks = [figures.Line(var, "VaR 95%:"), figures.Line(cvar, "CVaR 95%:")]
        out |= {
            f"book {method}": teaching.book(e.positions, method, p),
            f"worth {method}": figures.steps(e.worth, p, **text),
            f"limits {method}": teaching.shares(decisions.most_used(e), p, name="limit", limit=limit, **text),
            f"loss {method}": teaching.scenario_losses(e.loss, e.broken, p, marks=marks),
        }
    return out


def lab_figures(p) -> dict:
    """The figures that only the lab draws, from made-up losses: one book is empty, one breaks limits."""
    loss = np.random.default_rng(1).normal(0, 0.02, 60)
    data = pd.DataFrame(
        {
            "method": np.repeat(["B2", "SP-CVaR"], 60),
            "scenario": np.tile(np.arange(1, 61), 2),
            "loss": np.r_[loss, np.zeros(60)],
            "broken": np.r_[loss > 0.01, np.zeros(60, dtype=bool)],
        }
    )
    tails = pd.DataFrame(
        {"method": ["B2", "SP-CVaR"], "mean": [loss.mean(), 0], "var": 0.03, "cvar": 0.04, "broken": 0.3}
    ).assign(stuck=0.0)
    out = {
        "outcomes": lab_charts.outcomes(data, tails, p),
        "outcomes, all limits hold": lab_charts.outcomes(data[~data.broken], tails, p),
    }
    for name in variants.FAMILIES:
        lines, order = variants.over_time(RESULTS, name, "wealth")
        colours = [*(p.steps if len(order) == 6 else p.steps[::2]), p.cash]
        out[f"variants of {name}"] = studies.curves(
            lines, p, x="date", order=order, x_title=None, title="unit", label="Some measure", colours=colours
        )
    return out


def every_lesson():
    for p in (LIGHT, DARK):
        for name, fig in (teaching_figures(p) | lab_figures(p)).items():
            yield (None, None, p, name), fig, fig.chart.to_dict()


def every_figure():
    for period in ("validation", "test"):
        for methods in (METHODS, ("B2", "SP-MS"), ("SP",)):
            for p in (LIGHT, DARK):
                found = line_figures(period, methods, p) | other_figures(period, methods, p)
                for name, fig in found.items():
                    yield (period, methods, p, name), fig, fig.chart.to_dict()


def every_study():
    for p in (LIGHT, DARK):
        for name, fig in experiment_figures(p).items():
            yield (None, None, p, name), fig, fig.chart.to_dict()
        for period in ("validation", "test"):
            for method in ("SP", "SP-CVaR"):
                for name, fig in book_figures(period, method, p).items():
                    yield (period, method, p, name), fig, fig.chart.to_dict()


FIGURES = list(every_figure())
STUDIES = list(every_study())  # the series are not the seven methods, or not one line per method
LESSONS = list(every_lesson())


def test_one_scale_for_each_axis() -> None:
    for where, _, spec in FIGURES + STUDIES + LESSONS:
        for n in nodes(spec):
            independent = {k for k, v in n.get("resolve", {}).get("scale", {}).items() if v == "independent"}
            assert independent <= {"color"}, where  # the ink of a number is not on the scale of its cell
        for channel in ("x", "y"):
            scales = [str(e["scale"]) for e in encodings(spec, channel) if e.get("scale")]
            assert len(set(scales)) <= 1, (where, channel)


def test_a_method_keeps_its_colour_after_any_filter() -> None:
    seen = 0
    for (period, methods, p, name), _, spec in FIGURES:
        for e in encodings(spec, "color"):
            if e.get("field") == "method":
                seen += 1
                assert e["scale"]["domain"] == list(SERIES), (period, methods, name)
                assert e["scale"]["range"] == [*p.methods, p.cash], (period, methods, name)
    assert seen > 100
    assert len(set(LIGHT.methods)) == len(set(DARK.methods)) == len(METHODS) == 7


def test_a_method_that_is_not_highlighted_is_grey_and_the_others_keep_their_colour() -> None:
    for name, fig in line_figures("validation", METHODS, LIGHT, highlight=HIGHLIGHT).items():
        colours = next(e for e in encodings(fig.chart.to_dict(), "color") if e.get("field") == "method")
        shown = dict(zip(colours["scale"]["domain"], colours["scale"]["range"], strict=True))
        own = dict(zip(METHODS, LIGHT.methods, strict=True))
        assert {m: shown[m] for m in HIGHLIGHT} == {m: own[m] for m in HIGHLIGHT}, name
        assert {shown[m] for m in METHODS if m not in HIGHLIGHT} == {LIGHT.muted}, name


def test_a_legend_names_every_line_when_there_are_two_or_more() -> None:
    for (period, methods, _, name), fig, spec in FIGURES:
        if "date" not in fig.table or name == "loss and var":
            continue
        drawn = [c for c in fig.table.columns if c != "date"]
        assert drawn == [*methods, *(["cash"] if name == "wealth" else [])], name
        legends = [e["legend"] for e in encodings(spec, "color") if e.get("field") == "method"]
        for legend in legends:
            assert (legend is None) if len(drawn) == 1 else (legend["values"] == drawn), (period, name)


def test_a_chart_by_method_without_legend_names_the_methods_on_its_axis() -> None:
    for (_, _, _, name), _, spec in FIGURES:
        if name in ("sharpe", "stress", "above"):
            assert any(e.get("field") == "method" for e in encodings(spec, "y")), name


def test_every_figure_has_its_table_and_its_description() -> None:
    for where, fig, _ in FIGURES + STUDIES + LESSONS:
        assert len(fig.table) > 0 and len(fig.alt) > 20, where
        assert set(fig.formats) <= set(fig.table.columns), where


def test_time_axes_are_given_as_dates() -> None:
    """Streamlit's build of Vega-Lite draws an empty chart when a time domain is in milliseconds."""
    seen = 0
    for where, _, spec in FIGURES + STUDIES:
        for e in encodings(spec, "x"):
            if e.get("type") == "temporal" and e.get("scale"):
                if "domain" not in e["scale"]:  # the map of a book takes its weeks from the data
                    assert where[-1] == "map", where
                    continue
                seen += 1
                assert all(set(d) == {"year", "month", "date"} for d in e["scale"]["domain"]), where
    assert seen > 50


def test_a_legend_names_every_series_of_an_experiment() -> None:
    seen = 0
    for (_, _, p, name), fig, spec in STUDIES:
        for e in encodings(spec, "color"):
            if e.get("field") != "series":
                continue
            seen += 1
            names, colours = e["scale"]["domain"], e["scale"]["range"]
            assert len(names) == len(colours) == len(set(colours)) >= 2, name
            assert set(colours) <= {*p.methods, *p.steps}, name
            assert e["legend"]["orient"] == "top", name
            # what a phone can hold: 300 pixels for the names of a row
            widest = max(map(len, names)) * 7 + 24
            assert e["legend"]["columns"] == 1 or widest * e["legend"]["columns"] <= 300, (name, widest)
        if "date" in fig.table and name != "map":
            assert len(fig.table.columns) >= 3, name
    assert seen == 2 * 6 + 8 * 3  # six experiments, and three charts of four books, in two palettes


def test_an_end_of_a_run_has_a_colour_a_sign_and_a_name() -> None:
    assert set(STATES) == set(experiments.STATES.values())
    assert len({sign for _, sign in STATES.values()}) == len({colour for colour, _ in STATES.values()}) == 4
    for (_, _, p, name), _, spec in STUDIES:
        if name == "outcomes":
            scale = next(e for e in encodings(spec, "color") if e.get("field") == "legend")["scale"]
            assert [d.split(" ")[0] for d in scale["domain"]] == [sign for _, sign in STATES.values()]
            assert all(contrast(p.ink, cell) >= 7 for cell in scale["range"])


def test_numbers_and_times_are_written_for_a_reader() -> None:
    assert studies.number(-0.123, ".2f") == "−0.12" and studies.number(float("nan"), ".2f") == "–"
    assert [studies.duration(s) for s in (0.14, 34.4, 311.1)] == ["0.1 s", "34 s", "5.2 min"]
    assert studies._decades(pd.Series([0.05, 6.5])) == [0.01, 0.1, 1.0, 10.0]


def test_a_teaching_figure_uses_the_colours_of_the_palette_and_names_them() -> None:
    legends = 0
    for (_, _, p, name), _, spec in LESSONS:
        allowed = {*p.methods, *p.steps, p.gain, p.loss, p.total, p.muted, p.ink, p.second_ink, p.surface}
        allowed |= {p.cash}
        for e in encodings(spec, "color"):
            if "scale" not in e or "range" not in e["scale"]:
                continue
            names, colours = e["scale"]["domain"], e["scale"]["range"]
            assert len(names) == len(colours) and set(colours) <= allowed, name
            if e.get("legend"):
                legends += 1
                assert e["legend"]["orient"] == "top", name
                widest = max(map(len, map(str, names))) * 7 + 24  # what a phone can hold: 300 pixels
                columns = e["legend"].get("columns", len(names))
                assert columns == 1 or widest * columns <= 300, name
    assert legends > 10


def test_the_losses_of_the_scenarios_are_all_drawn_and_no_line_crosses_a_name() -> None:
    for (_, _, _, name), fig, spec in LESSONS:
        if not name.startswith("loss"):
            continue
        assert fig.table.scenarios.sum() == 100, name
        lines = next(v for v in spec["datasets"].values() if "foot" in v[0])
        by_value = sorted(lines, key=lambda r: r["value"])
        assert [r["name"].split(" ")[0] for r in by_value] == ["VaR", "CVaR"], name
        low, high = by_value  # the name of the right line stands above the end of the left line
        assert low["top"] < high["at"] and low["at"] < low["top"], name


def test_the_window_zooms_the_lines() -> None:
    window = (pd.Timestamp("2015-01-01"), pd.Timestamp("2016-12-31"))
    for name, fig in line_figures("validation", METHODS, LIGHT, window=window).items():
        assert fig.table.date.between(*window).all() and len(fig.table) >= 100, name
    data = saved.losses_and_var(RESULTS, "validation", "SP")
    assert figures.losses_against_var(data, "SP", LIGHT, window=window).table.date.between(*window).all()


def test_the_bridge_goes_from_zero_to_the_net_gain() -> None:
    data = saved.bridge(RESULTS, "validation", "B1").set_index("step").value
    costs = data[list(saved.COST_PARTS.values())]
    assert data["gross gain"] + costs.sum() == pytest.approx(data["net gain"], abs=1e-6)
    assert (costs <= 0).all()


# ------------------------------------------------------------------------------ colours
def test_colour_arithmetic() -> None:
    assert contrast("#000000", "#ffffff") == pytest.approx(21)
    assert contrast("#257de0", "#257de0") == pytest.approx(1)
    assert blend(0.5, (0, 1), ("#000000", "#ffffff")) == "#808080"
    assert blend(-9, (-1, 0, 1), ("#112233", "#000000", "#ffffff")) == "#112233"
    assert readable_on("#ffffff") == LIGHT.ink and readable_on("#101010") == "#ffffff"


@pytest.mark.parametrize("dark", [False, True])
def test_the_numbers_of_a_heat_table_can_be_read(dark: bool) -> None:
    p = palette(dark)
    for stops, colours in (((-1, 0, 1), (p.loss, p.middle, p.gain)), ((0, 1), p.ramp)):
        for k in range(41):
            cell = blend(stops[0] + k * (stops[-1] - stops[0]) / 40, stops, colours)
            assert contrast(readable_on(cell), cell) >= 4.0, (dark, cell)


@pytest.mark.parametrize("dark", [False, True])
def test_text_colours_reach_the_contrast_of_small_text(dark: bool) -> None:
    p = palette(dark)
    assert contrast(p.ink, p.surface) >= 7 and contrast(p.second_ink, p.surface) >= 4.5
