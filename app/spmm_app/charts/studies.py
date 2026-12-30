"""Figures of the experiments, of the books and of the draws: the series are not the seven methods.

Same rules as ``figures.py``: one scale per axis, a legend for two series or more, the numbers on
hover and in a table. Series take the first colours of the same tested order.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Mapping, Sequence

import altair as alt
import numpy as np
import pandas as pd

from .figures import AXIS, FRAME, LEGEND, ROW, Figure, Line, _method_axis, _row_axis, _time_axis, colour_scale
from .palette import STATUS, Palette, slots, tint

THIN = 21  # pixels per row in a long list


def number(value: float, fmt: str) -> str:
    """A number as text, with a real minus sign, and a dash when there is none."""
    if value is None or not np.isfinite(value):
        return "–"
    return format(value, fmt).replace("-", "−")


def _columns(names: Sequence[str]) -> int:
    """How many names of a legend fit beside each other on a phone."""
    longest = max(map(len, names))
    return 3 if longest <= 9 else 2 if longest <= 17 else 1


def _legend(names: Sequence[str]) -> alt.Legend | None:
    if len(names) < 2:
        return None
    return alt.Legend(
        title=None,
        orient="top",
        direction="horizontal",
        columns=_columns(names),
        labelLimit=0,
        symbolSize=80,
        rowPadding=4,
    )


def _legend_room(names: Sequence[str]) -> int:
    """Pixels to add for the rows of a legend after the first one."""
    return 0 if len(names) < 2 else 20 * (-(-len(names) // _columns(names)) - 1)


def _decades(values: pd.Series) -> list[float]:
    """The powers of ten that a log axis shows; one in two when there are many."""
    low, high = (math.floor(math.log10(v)) for v in (values.min(), values.max()))
    return [10.0**k for k in range(low, high + 2, 2 if high - low > 5 else 1)]


def _series_colour(order: Sequence[str], colours: Sequence[str]) -> alt.Color:
    scale = alt.Scale(domain=list(order), range=list(colours))
    return alt.Color("series:N", scale=scale, sort=list(order), legend=_legend(order))


# ------------------------------------------------------------------------------ curves
def curves(
    data: pd.DataFrame,
    p: Palette,
    *,
    x: str,
    order: Sequence[str],
    x_title: str | None,
    title: str,
    label: str,
    fmt: str = ".2f",
    axis_format: str | None = None,
    x_log: bool = False,
    x_values: Sequence[float] | None = None,
    x_format: str = ",d",
    y_scale: str = "linear",
    y_domain: tuple[float, float] | None = None,
    y_values: Sequence[float] | None = None,
    points: bool = False,
    reference: Sequence[Line] = (),
    colours: Sequence[str] | None = None,
    window: tuple[pd.Timestamp, pd.Timestamp] | None = None,
    height: int = 320,
) -> Figure:
    """One line per series. ``data``: ``x`` (a number or a date), series, value."""
    data = data[[x, "series", "value"]].dropna()
    if window is not None:
        data = data[data[x].between(*window)]
    names = [s for s in order if s in set(data.series)]
    time = pd.api.types.is_datetime64_any_dtype(data[x])
    if time:
        data = data.rename(columns={x: "date"})
        x = "date"
        x_axis = _time_axis(data.date.min(), data.date.max())
    else:
        ends = [float(data[x].min()), float(data[x].max())]
        scale = alt.Scale(type="log" if x_log else "linear", domain=ends, nice=False, padding=12)
        ticks = {"values": list(x_values)} if x_values is not None else {"tickCount": 6}
        x_axis = alt.X(
            f"{x}:Q",
            title=x_title,
            scale=scale,
            axis=alt.Axis(grid=False, format=x_format, labelFlush=False, **ticks),
        )
    options = {"constant": 1} if y_scale == "symlog" else {}
    if y_domain is not None:
        options |= {"domain": list(y_domain), "nice": False}
    if y_scale == "log" and y_values is None:
        y_values = _decades(data["value"])
    given = {"values": list(y_values)} if y_values is not None else {"tickCount": 6}
    y = alt.Y(
        "value:Q",
        title=title,
        scale=alt.Scale(type=y_scale, **options),
        axis=alt.Axis(format=axis_format or fmt, minExtent=AXIS, maxExtent=AXIS, labelFlush=False, **given),
    )
    shades = list(colours) if colours is not None else slots(p, len(order))
    colour = _series_colour(names, [shades[list(order).index(n)] for n in names])
    base = alt.Chart(data).encode(x=x_axis, y=y, color=colour)
    layers = []
    for r in reference:
        mark = alt.Chart(pd.DataFrame({"value": [r.value], "name": [r.name]}))
        layers.append(
            mark.mark_rule(strokeDash=[6, 4], strokeWidth=1.5, color=p.second_ink).encode(y="value:Q")
        )
    layers.append(base.mark_line(strokeWidth=2, strokeJoin="round", strokeCap="round", clip=True))
    if points:
        layers.append(base.mark_circle(size=70, opacity=1, stroke=p.surface, strokeWidth=1.5, clip=True))
    for r in reference:
        mark = alt.Chart(pd.DataFrame({"value": [r.value], "name": [r.name]}))
        place = {"align": "left", "baseline": "bottom", "dx": 4, "dy": -3, "fontSize": 12}
        text = mark.encode(y="value:Q", x=alt.value(0), text="name:N")
        layers += [
            text.mark_text(**place, stroke=p.surface, strokeWidth=4, strokeJoin="round"),
            text.mark_text(**place, color=p.ink),
        ]
    wide = data.pivot(index=x, columns="series", values="value")[names]
    layers.append(_crosshair(wide, x, time, x_title or "Date", x_format, fmt, p))
    chart = alt.layer(*layers).properties(height=height + _legend_room(names))
    table = wide.reset_index().rename(columns={x: "date" if time else (x_title or x)})
    table.columns.name = None
    return Figure(chart, table, f"{label}: {', '.join(names)}.", {n: fmt for n in names})


def _crosshair(wide: pd.DataFrame, x: str, time: bool, x_title: str, x_format: str, fmt: str, p: Palette):
    """A vertical line at the nearest x with the value of every series, written before it is drawn."""
    said = pd.DataFrame({f"s{k}": [number(v, fmt) for v in wide[c]] for k, c in enumerate(wide.columns)})
    said.insert(0, x, wide.index.to_numpy())
    nearest = alt.selection_point(nearest=True, on="pointerover", clear="pointerout", fields=[x], empty=False)
    kind, form = ("T", "%d %b %Y") if time else ("Q", x_format)
    tips = [alt.Tooltip(f"{x}:{kind}", title=x_title, format=form)]
    tips += [alt.Tooltip(f"s{k}:N", title=str(c)) for k, c in enumerate(wide.columns)]
    seen = alt.condition(nearest, alt.value(0.9), alt.value(0))
    rule = alt.Chart(said).mark_rule(color=p.second_ink, strokeWidth=1)
    return rule.encode(x=f"{x}:{kind}", tooltip=tips, opacity=seen).add_params(nearest)


def frontier(
    data: pd.DataFrame,
    p: Palette,
    *,
    order: Sequence[str],
    x_title: str,
    title: str,
    x_label: str,
    label: str,
    x_fmt: str,
    fmt: str,
    point: str,
    zero: bool = False,
    below: Collection[str] = (),
    height: int = 320,
) -> Figure:
    """What a setting costs against what it gives: one line per series, one named dot per setting.

    ``data``: series, x, value, name (the setting; empty text when a neighbour already names it).
    ``below``: series whose names stand under their dots, where two lines come close.
    """
    names = [s for s in order if s in set(data.series)]
    colour = _series_colour(names, slots(p, len(names)))
    low, high = data.x.min(), data.x.max()
    pad = 0.08 * (high - low)
    x = alt.X(
        "x:Q",
        title=x_title,
        scale=alt.Scale(domain=[0 if zero else low - pad, high + 2 * pad], nice=False),
        axis=alt.Axis(format=x_fmt, tickCount=6),
    )
    y_axis = alt.Axis(format=fmt, minExtent=AXIS, maxExtent=AXIS, tickCount=6, labelFlush=False)
    y = alt.Y("value:Q", title=title, axis=y_axis)
    base = alt.Chart(data).encode(x=x, y=y, color=colour, order="step:Q")
    tips = [
        alt.Tooltip("series:N", title="Series"),
        alt.Tooltip("setting:N", title=point),
        alt.Tooltip("x:Q", title=x_label, format=x_fmt),
        alt.Tooltip("value:Q", title=label, format=fmt),
    ]
    chart = alt.layer(
        base.mark_line(strokeWidth=2),
        base.mark_circle(size=90, opacity=1, stroke=p.surface, strokeWidth=1.5).encode(tooltip=tips),
        *(
            alt.Chart(data[(data.name != "") & (data.series.isin(below) == under)])
            .mark_text(**place, color=p.ink, fontSize=12)
            .encode(x=x, y=y, text="name:N")
            for under, place in (
                (False, {"align": "left", "baseline": "bottom", "dx": 7, "dy": -5}),
                (True, {"align": "right", "baseline": "top", "dx": -3, "dy": 8}),
            )
        ),
    ).properties(height=height + _legend_room(names))
    table = data[["series", "setting", "x", "value"]]
    table = table.rename(columns={"setting": point, "x": x_label, "value": label})
    return Figure(chart, table, f"{label} against {x_label.lower()}.", {x_label: x_fmt, label: fmt})


# ------------------------------------------------------------------------------ many dots per row
def strips(
    data: pd.DataFrame,
    p: Palette,
    *,
    rows: Sequence[str],
    order: Sequence[str],
    title: str,
    label: str,
    fmt: str,
    axis_format: str | None = None,
    what: str,
    each: str,
    marks: pd.DataFrame | None = None,
    mark_name: str = "",
    domain: tuple[float, float] | None = None,
) -> Figure:
    """Every single value of a row as a dot, one lane per series inside the row.

    ``data``: row, series, each (what one dot is: a date, a tree), value. ``marks``: row, value of a
    vertical mark (a target). Dots of one lane are spread a little so that equal values stay visible.
    """
    lanes = len(order)
    drawn = data.copy()
    place = drawn.groupby(["row", "series"]).cumcount()
    count = drawn.groupby(["row", "series"])["value"].transform("size")
    drawn["lane"] = [(list(order).index(s) + 0.5) / lanes for s in drawn.series]
    drawn["lane"] += 0.55 / lanes * (place / (count - 1).clip(lower=1) - 0.5)
    step = ROW if lanes == 1 else 38
    y = _row_axis("row", rows)
    scale = alt.Scale(domain=list(domain), nice=False) if domain else alt.Scale()
    x = alt.X("value:Q", title=title, scale=scale, axis=alt.Axis(format=axis_format or fmt, tickCount=6))
    dots = (
        alt.Chart(drawn)
        .mark_circle(size=34, opacity=0.75)
        .encode(
            x=x,
            y=y,
            yOffset=alt.YOffset("lane:Q", scale=alt.Scale(domain=[0, 1])),
            color=_series_colour(order, slots(p, lanes)),
            tooltip=[
                alt.Tooltip("row:N", title=what),
                alt.Tooltip("series:N", title="Series"),
                alt.Tooltip("each:N", title=each),
                alt.Tooltip("value:Q", title=label, format=fmt),
            ],
        )
    )
    layers = [dots]
    if marks is not None:
        tick = alt.Chart(marks).mark_tick(thickness=3, size=step * 0.8, color=p.ink)
        said = [alt.Tooltip("row:N", title=what), alt.Tooltip("value:Q", title=mark_name, format=fmt)]
        layers.append(tick.encode(x=x, y=y, tooltip=said))
    chart = alt.layer(*layers).properties(
        height=step * len(rows) + FRAME + (LEGEND // 2 + _legend_room(order) if lanes > 1 else 0)
    )
    table = data.rename(columns={"row": what, "each": each, "value": label})
    return Figure(chart, table, f"{label}, one dot per {each.lower()}, for {len(rows)} rows.", {label: fmt})


def spread(
    data: pd.DataFrame,
    p: Palette,
    *,
    kinds: tuple[str, str],
    title: str,
    label: str,
    fmt: str = ".2f",
) -> Figure:
    """Several values of each method on one row: the first kind hollow, the second filled.

    ``data``: method, kind, value.
    """
    y = _method_axis(data.method)
    colour = alt.Color("method:N", scale=colour_scale(p), legend=None)
    shape = alt.Shape(
        "kind:N",
        scale=alt.Scale(domain=list(kinds), range=["circle", "diamond"]),
        legend=alt.Legend(
            title=None,
            orient="top",
            direction="horizontal",
            labelLimit=0,
            symbolStrokeColor=p.ink,
            symbolSize=90,
        ),
    )
    x = alt.X("value:Q", title=title, axis=alt.Axis(tickCount=7))
    tips = [
        alt.Tooltip("method:N", title="Method"),
        alt.Tooltip("kind:N", title="Run"),
        alt.Tooltip("value:Q", title=label, format=fmt),
    ]
    ends = data.groupby("method").value.agg(low="min", high="max").reset_index()
    base = alt.Chart(data).encode(x=x, y=y, color=colour, shape=shape, tooltip=tips)
    zero = alt.Chart(pd.DataFrame({"zero": [0.0]})).mark_rule(color=p.second_ink, strokeWidth=1)
    chart = alt.layer(
        zero.encode(x=alt.X("zero:Q", title=title)),
        alt.Chart(ends)
        .mark_rule(strokeWidth=2, opacity=0.5)
        .encode(x=alt.X("low:Q", title=title), x2="high:Q", y=y, color=colour),
        # the hollow marks hide the line behind them: a disc in the colour of the page, then the ring
        alt.Chart(data[data.kind == kinds[0]])
        .mark_circle(size=80, opacity=1, color=p.surface)
        .encode(x=x, y=y),
        base.transform_filter(alt.datum.kind == kinds[0]).mark_point(size=80, opacity=1, strokeWidth=2),
        base.transform_filter(alt.datum.kind == kinds[1]).mark_point(size=110, opacity=1, filled=True),
    ).properties(height=ROW * data.method.nunique() + FRAME + LEGEND // 2)
    table = data.rename(columns={"kind": "run", "value": label})
    return Figure(chart, table, f"{label}: {kinds[0]} and {kinds[1]}, by method.", {label: fmt})


def intervals(
    data: pd.DataFrame, p: Palette, *, kinds: tuple[str, str], title: str, label: str, fmt: str = ".2f"
) -> Figure:
    """A value with its interval on each row. ``data``: row, value, low, high, kind, and further columns
    that only the table shows. The first kind is grey, the second in colour."""
    present = [k for k in kinds if k in set(data.kind)]
    colours = dict(zip(kinds, (p.total, p.methods[0]), strict=True))
    scale = alt.Scale(domain=present, range=[colours[k] for k in present])
    colour = alt.Color("kind:N", scale=scale, legend=_legend(present))
    y = _row_axis("row", list(data.row))
    tips = [
        alt.Tooltip("row:N", title="Pair"),
        alt.Tooltip("value:Q", title=label, format=fmt),
        alt.Tooltip("low:Q", title="95% interval, from", format=fmt),
        alt.Tooltip("high:Q", title="to", format=fmt),
    ]
    base = alt.Chart(data).encode(y=y, color=colour, tooltip=tips)
    zero = alt.Chart(pd.DataFrame({"zero": [0.0]})).mark_rule(color=p.second_ink, strokeWidth=1)
    low, high = min(0.0, data.low.min()), data.high.max()
    scale = alt.Scale(domain=[low - 0.03 * (high - low), high + 0.03 * (high - low)], nice=False)
    x = alt.X("value:Q", title=title, scale=scale, axis=alt.Axis(tickCount=7))
    chart = alt.layer(
        zero.encode(x=alt.X("zero:Q", title=title)),
        base.mark_rule(strokeWidth=2).encode(x=alt.X("low:Q", title=title), x2="high:Q"),
        base.mark_circle(size=80, opacity=1, stroke=p.surface, strokeWidth=1.5).encode(x=x),
    ).properties(height=THIN * len(data) + FRAME + LEGEND)
    shown = {"row": "pair", "value": label, "low": "95% interval, from", "high": "to"}
    table = data.drop(columns="kind").rename(columns=shown)
    return Figure(chart, table, f"{label} with its 95% interval for {len(data)} pairs.", {})


# ------------------------------------------------------------------------------ how runs ended
def outcomes(
    data: pd.DataFrame,
    p: Palette,
    *,
    rows: Sequence[str],
    columns: Sequence[str],
    states: Mapping[str, tuple[str, str]],
) -> Figure:
    """A cell per algorithm and problem: how the run ended (colour, sign, name) and how long it took.

    ``data``: row, column, state, time, iterations, gap. ``states``: state -> (status colour, sign).
    """
    present = [s for s in states if s in set(data.state)]
    drawn = data.assign(
        said=[f"{states[s][1]} {duration(t)}" for s, t in zip(data.state, data.time, strict=True)],
        gap_said=[number(g, ".2g" if abs(g) < 1 else ".1f") for g in data.gap],
        legend=[f"{states[s][1]} {s}" for s in data.state],
        time_said=[duration(t) for t in data.time],
    )
    scale = alt.Scale(
        domain=[f"{states[s][1]} {s}" for s in present],
        range=[tint(STATUS[states[s][0]], p) for s in present],
    )
    x_axis = alt.Axis(
        orient="top",
        labelAngle=0,
        ticks=False,
        domain=False,
        labelFlush=False,
        labelOverlap=False,
        labelFontSize=10,
    )
    base = alt.Chart(drawn).encode(
        x=alt.X("column:N", sort=list(columns), title=None, axis=x_axis),
        y=_row_axis("row", rows),
        tooltip=[
            alt.Tooltip("row:N", title="Algorithm"),
            alt.Tooltip("column:N", title="Tree"),
            alt.Tooltip("state:N", title="Ended"),
            alt.Tooltip("iterations:Q", title="Iterations"),
            alt.Tooltip("time_said:N", title="Time"),
            alt.Tooltip("gap_said:N", title="Distance to the optimum (bp)"),
        ],
    )
    legend = alt.Legend(
        title=None,
        orient="bottom",
        direction="horizontal",
        columns=1,
        labelLimit=0,
        symbolType="square",
        symbolSize=160,
    )
    chart = alt.layer(
        base.mark_rect(stroke=p.surface, strokeWidth=2, cornerRadius=3).encode(
            color=alt.Color("legend:N", scale=scale, legend=legend)
        ),
        base.mark_text(fontSize=12, color=p.ink).encode(text="said:N"),
    ).properties(height=ROW * len(rows) + FRAME // 2 + 20 * len(present) + 12)
    names = {"row": "algorithm", "column": "tree", "state": "ended", "time": "seconds", "gap": "distance, bp"}
    table = data[["row", "column", "state", "iterations", "time", "gap"]].rename(columns=names)
    return Figure(
        chart, table, "How each algorithm ended on each tree.", {"seconds": ".1f", "distance, bp": ".4f"}
    )


def duration(seconds: float) -> str:
    if seconds < 10:
        return f"{seconds:.1f} s"
    return f"{seconds:.0f} s" if seconds < 100 else f"{seconds / 60:.1f} min"


# ------------------------------------------------------------------------------ books
def areas(
    data: pd.DataFrame,
    p: Palette,
    *,
    order: Sequence[str],
    title: str,
    label: str,
    fmt: str = ".1f",
    window: tuple[pd.Timestamp, pd.Timestamp] | None = None,
    height: int = 300,
) -> Figure:
    """Parts of a whole over time, the positive ones above zero and the negative ones below.

    ``data``: date, series, value; a series may appear twice on a date (its long and its short side).
    """
    if window is not None:
        data = data[data.date.between(*window)]
    parts = []
    for sign, side in ((1, data[data.value >= 0]), (-1, data[data.value < 0])):
        wide = side.pivot_table(index="date", columns="series", values="value", aggfunc="sum")
        wide = wide.reindex(index=sorted(set(data.date)), columns=list(order)).fillna(0.0)
        top = wide.cumsum(axis=1)
        long = pd.DataFrame(
            {
                "low": (top - wide).stack(),
                "high": top.stack(),
                "value": wide.stack(),
            }
        )
        if (long.value != 0).any():
            parts.append(long.reset_index().assign(side="long" if sign > 0 else "short"))
    drawn = pd.concat(parts, ignore_index=True)
    drawn.columns = ["date", "series", "low", "high", "value", "side"]
    x = _time_axis(drawn.date.min(), drawn.date.max())
    y_axis = alt.Axis(format=fmt, minExtent=AXIS, maxExtent=AXIS, tickCount=6, labelFlush=False)
    y = alt.Y("low:Q", title=title, axis=y_axis)
    colour = _series_colour(order, slots(p, len(order)))
    layers = [
        alt.Chart(drawn)
        .mark_area(stroke=p.surface, strokeWidth=0.5, clip=True)
        .encode(x=x, y=y, y2="high:Q", color=colour, detail="side:N")
    ]
    zero = alt.Chart(pd.DataFrame({"zero": [0.0]})).mark_rule(color=p.second_ink, strokeWidth=1)
    wide = data.pivot_table(index="date", columns="series", values="value", aggfunc="sum")
    wide = wide.reindex(columns=list(order))
    layers += [zero.encode(y="zero:Q"), _crosshair(wide, "date", True, "Date", "", ".2f", p)]
    chart = alt.layer(*layers).properties(height=height + _legend_room(order))
    table = wide.reset_index()
    table.columns.name = None
    return Figure(chart, table, f"{label} over time: {', '.join(order)}.", {c: ".2f" for c in order})


def book_map(
    data: pd.DataFrame,
    p: Palette,
    *,
    rows: Sequence[str],
    limit: float,
    label: str,
    window: tuple[pd.Timestamp, pd.Timestamp] | None = None,
) -> Figure:
    """Instruments against time, blue for long and red for short; ``limit``: value of the full colour.

    ``data``: date, end, ticker, value.
    """
    if window is not None:
        data = data[data.date.between(*window)]
    scale = alt.Scale(
        domain=[-limit, 0, limit], range=[p.loss, p.middle, p.gain], clamp=True, interpolate="rgb"
    )
    legend = alt.Legend(
        title=None, orient="top", direction="horizontal", format=".0%", gradientLength=220, tickCount=3
    )
    # the range comes from the data: given by hand, it is declared for x and for x2, with a warning
    x = _time_axis(data.date.min(), data.end.max())
    x.scale = alt.Scale(nice=False)
    chart = (
        alt.Chart(data)
        .mark_rect(clip=True)
        .encode(
            x=x,
            x2="end:T",
            y=alt.Y(
                "ticker:N",
                sort=list(rows),
                title=None,
                axis=alt.Axis(ticks=False, domain=False, labelOverlap=False, labelFlush=False),
            ),
            color=alt.Color("value:Q", scale=scale, legend=legend),
            tooltip=[
                alt.Tooltip("ticker:N", title="Instrument"),
                alt.Tooltip("date:T", title="From", format="%d %b %Y"),
                alt.Tooltip("end:T", title="to", format="%d %b %Y"),
                alt.Tooltip("value:Q", title=label, format=".1%"),
            ],
        )
        .properties(height=16 * len(rows) + FRAME + LEGEND // 2)
    )
    table = data.pivot(index="date", columns="ticker", values="value")[list(rows)].reset_index()
    table.columns.name = None
    return Figure(chart, table, f"{label} by instrument over time.", {t: ".1%" for t in rows})


def ranked(data: pd.DataFrame, p: Palette, *, title: str, label: str, fmt: str = ".1%") -> Figure:
    """One bar per instrument, from the largest gain to the largest loss. ``data``: ticker, value and
    columns that the table and the tooltip show."""
    data = data.sort_values("value", ascending=False)
    low, high = min(0.0, data.value.min()), max(0.0, data.value.max())
    room = 0.2 * (high - low or 1.0)  # for the numbers, on a phone too
    scale = alt.Scale(domain=[low - (room if low < 0 else 0), high + room], nice=False)
    rows = list(data.ticker)
    drawn = data.assign(said=[number(v, fmt) for v in data.value])
    axis = alt.Axis(ticks=False, domain=False, labelOverlap=False, labelFlush=False)
    extra = [c for c in data.columns if c not in ("ticker", "value")]
    base = alt.Chart(drawn).encode(
        x=alt.X("value:Q", title=title, scale=scale, axis=alt.Axis(format=".0%", tickCount=6)),
        y=alt.Y("ticker:N", sort=rows, title=None, axis=axis),
        tooltip=[
            alt.Tooltip("ticker:N", title="Instrument"),
            alt.Tooltip("value:Q", title=label, format=fmt),
            *(
                alt.Tooltip(
                    f"{c}:{'Q' if pd.api.types.is_numeric_dtype(data[c]) else 'N'}", title=c, format=".1%"
                )
                if pd.api.types.is_numeric_dtype(data[c])
                else alt.Tooltip(f"{c}:N", title=c)
                for c in extra
            ),
        ],
    )
    text = base.encode(text="said:N")
    chart = alt.layer(
        base.mark_bar(size=12, cornerRadiusEnd=3).encode(
            color=alt.condition(alt.datum.value >= 0, alt.value(p.gain), alt.value(p.loss))
        ),
        text.transform_filter(alt.datum.value >= 0).mark_text(align="left", dx=5, color=p.ink, fontSize=11),
        text.transform_filter(alt.datum.value < 0).mark_text(align="right", dx=-5, color=p.ink, fontSize=11),
    ).properties(height=THIN * len(rows) + FRAME)
    formats = {label: fmt} | {c: ".1%" for c in extra if pd.api.types.is_numeric_dtype(data[c])}
    return Figure(chart, data.rename(columns={"value": label}), f"{label} by instrument.", formats)
