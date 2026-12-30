"""The chart rules of memo 19 §3, checked on the Vega-Lite text of every figure, on the real results."""

from __future__ import annotations

import pandas as pd
import pytest

from spmm_app import wiring
from spmm_app.charts import figures
from spmm_app.charts.palette import DARK, LIGHT, SERIES, blend, contrast, palette, readable_on
from spmm_app.content.methods import METHODS
from spmm_app.services import results as saved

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


def nodes(spec):
    """Every dictionary of a specification."""
    if isinstance(spec, dict):
        yield spec
        for value in spec.values():
            yield from nodes(value)
    elif isinstance(spec, list):
        for value in spec:
            yield from nodes(value)


def encodings(spec: dict, channel: str) -> list[dict]:
    return [n["encoding"][channel] for n in nodes(spec) if channel in n.get("encoding", {})]


def every_figure():
    for period in ("validation", "test"):
        for methods in (METHODS, ("B2", "SP-MS"), ("SP",)):
            for p in (LIGHT, DARK):
                found = line_figures(period, methods, p) | other_figures(period, methods, p)
                for name, fig in found.items():
                    yield (period, methods, p, name), fig, fig.chart.to_dict()


FIGURES = list(every_figure())


def test_one_scale_for_each_axis() -> None:
    for where, _, spec in FIGURES:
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
    for where, fig, _ in FIGURES:
        assert len(fig.table) > 0 and len(fig.alt) > 20, where
        assert set(fig.formats) <= set(fig.table.columns), where


def test_time_axes_are_given_as_dates() -> None:
    """Streamlit's build of Vega-Lite draws an empty chart when a time domain is in milliseconds."""
    seen = 0
    for where, _, spec in FIGURES:
        for e in encodings(spec, "x"):
            if e.get("type") == "temporal" and e.get("scale"):
                seen += 1
                assert all(set(d) == {"year", "month", "date"} for d in e["scale"]["domain"]), where
    assert seen > 50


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
