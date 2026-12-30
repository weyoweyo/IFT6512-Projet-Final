"""The figures: each function takes a tidy table and returns the chart with the table it shows.

Rules kept here (memo 19 §3): one y-scale per chart; one colour per method, whatever the filter;
a legend as soon as two series are drawn, unless the axis already names them; text in text colours;
a crosshair with every series on time charts and a tooltip on every other mark.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field

import altair as alt
import pandas as pd

from .palette import CASH, METHODS, SERIES, Palette, blend, readable_on, series_colours

alt.data_transformers.disable_max_rows()  # the largest chart has about 3,000 points

ROW = 30  # pixels per method or per row
FRAME = 62  # pixels taken by an axis with its title: Streamlit counts them in the height of a chart
LEGEND = 48
BAR = 16
AXIS = 52  # same width of the y-axis on every time chart, so that charts one above the other line up


@dataclass(frozen=True)
class Figure:
    chart: alt.TopLevelMixin
    table: pd.DataFrame  # the plotted numbers: shown under the chart and offered as a download
    alt: str  # what a screen reader says
    formats: Mapping[str, str] = field(default_factory=dict)  # column of the table -> number format


@dataclass(frozen=True)
class Line:
    """A reference line (a limit, a target): its value and its name."""

    value: float
    name: str


def colour_scale(p: Palette, highlight: Collection[str] = ()) -> alt.Scale:
    return alt.Scale(domain=list(SERIES), range=series_colours(p, highlight))


def _legend(names: Sequence[str]) -> alt.Legend | None:
    shown = [s for s in SERIES if s in set(names)]
    if len(shown) < 2:
        return None
    return alt.Legend(  # rows of four, which a phone can hold
        title=None, orient="top", direction="horizontal", columns=4, values=shown, symbolStrokeWidth=3
    )


# ------------------------------------------------------------------------------ time charts
def lines(
    data: pd.DataFrame,
    value: str,
    p: Palette,
    *,
    title: str,
    label: str,
    fmt: str = ".2f",
    highlight: Collection[str] = (),
    log: bool = False,
    zero: bool = False,
    reference: Sequence[Line] = (),
    bands: pd.DataFrame | None = None,
    window: tuple[pd.Timestamp, pd.Timestamp] | None = None,
    height: int = 320,
) -> Figure:
    """One line per method against time. ``data`` has the columns date, method and ``value``."""
    data = data[["date", "method", value]].dropna()
    if window is not None:
        data = data[data.date.between(*window)]
    names = [s for s in SERIES if s in set(data.method)]
    first, last = data.date.min(), data.date.max()
    room = (last - first) * 0.07  # for the names at the end of the lines
    x = _time_axis(first, last, last + room)
    values = [*data[value], *(r.value for r in reference)]
    low, high = min(values), max(values)
    pad = 0.04 * (high - low or 1.0)
    if log:
        scale = alt.Scale(type="log", domain=[low / 1.04, high * 1.04], nice=False)
    else:
        scale = alt.Scale(domain=[0 if zero else low - pad, high + pad], nice=False)
    y = alt.Y(
        f"{value}:Q",
        title=title,
        scale=scale,
        axis=alt.Axis(format=fmt, minExtent=AXIS, maxExtent=AXIS, tickCount=6),
    )
    colour = alt.Color("method:N", scale=colour_scale(p, highlight), legend=_legend(names))
    base = alt.Chart(data).encode(x=x, y=y, color=colour, detail="method:N")

    layers: list[alt.Chart] = []
    if bands is not None and len(bands):
        shown = bands[(bands.end > first) & (bands.start < last)]
        shown = shown.assign(start=shown.start.clip(lower=first), end=shown.end.clip(upper=last))
        layers.append(
            alt.Chart(shown).mark_rect(color=p.shade, opacity=0.10).encode(x=alt.X("start:T"), x2="end:T")
        )
    layers += [_rule(r, p, fmt, first, last) for r in reference]
    # grey lines first, so that the highlighted ones lie on top of them
    front = [s for s in names if s != CASH and (not highlight or s in highlight)]
    back = [s for s in names if s != CASH and s not in front]
    if CASH in names:
        layers.append(
            base.transform_filter(alt.datum.method == CASH).mark_line(strokeWidth=1.5, strokeDash=[5, 3])
        )
    for group, width in ((back, 1.5), (front, 2)):
        if group:
            layers.append(
                base.transform_filter(alt.FieldOneOfPredicate("method", group)).mark_line(
                    strokeWidth=width, strokeJoin="round", strokeCap="round", clip=True
                )
            )
    layers += [part for r in reference for part in _rule_name(r, p, first)]
    layers += _end_names(data, value, p, [*front, *([CASH] if CASH in names else [])], log, height)
    layers.append(_crosshair(data, value, names, label, fmt, p))
    chart = alt.layer(*layers).properties(height=height)
    table = data.pivot(index="date", columns="method", values=value)[names].reset_index()
    table.columns.name = None
    text = f"{label} from {first:%B %Y} to {last:%B %Y} for {', '.join(names)}."
    return Figure(chart, table, text, {n: fmt for n in names})


def _time_axis(first: pd.Timestamp, last: pd.Timestamp, end: pd.Timestamp | None = None) -> alt.X:
    """The same time axis on every chart: years, or months with their year on a short window."""
    years = (last - first).days > 900
    axis = alt.Axis(
        grid=False,
        labelOverlap=True,
        labelFlush=False,
        format="%Y" if years else "%b %Y",
        tickCount="year" if years else 6,
    )
    # dates and not milliseconds: Streamlit's build of Vega-Lite draws nothing with the latter
    domain = [alt.DateTime(year=d.year, month=d.month, date=d.day) for d in (first, end or last)]
    return alt.X("date:T", title=None, scale=alt.Scale(domain=domain, nice=False), axis=axis)


def _rule(r: Line, p: Palette, fmt: str, first, last) -> alt.Chart:
    data = pd.DataFrame({"value": [r.value], "name": [r.name], "date": [first], "end": [last]})
    rule = alt.Chart(data).mark_rule(strokeDash=[6, 4], strokeWidth=1.5, color=p.second_ink)
    return rule.encode(
        y="value:Q", x="date:T", x2="end:T", tooltip=["name:N", alt.Tooltip("value:Q", format=fmt)]
    )


def _rule_name(r: Line, p: Palette, first) -> list[alt.Chart]:
    """The name of a reference line, over the lines, with a rim in the colour of the page."""
    data = pd.DataFrame({"value": [r.value], "name": [r.name], "date": [first]})
    place = {"align": "left", "baseline": "bottom", "dx": 4, "dy": -3, "fontSize": 12}
    text = alt.Chart(data).encode(y="value:Q", x="date:T", text="name:N")
    return [
        text.mark_text(**place, stroke=p.surface, strokeWidth=4, strokeJoin="round"),
        text.mark_text(**place, color=p.ink),
    ]


def _end_names(data, value: str, p: Palette, names: Sequence[str], log: bool, height: int) -> list[alt.Chart]:
    """The code of a method at the end of its line, when at most four lines (and cash) are named.

    Names that would touch are moved apart a little; one that would have to move too far from its
    line is left out, since the legend names it anyway.
    """
    if not names or len([n for n in names if n != CASH]) > 4:
        return []
    ends = data[data.method.isin(names)].sort_values("date").groupby("method").tail(1)
    level = (lambda v: math.log(v)) if log else float
    span = (level(data[value].max()) - level(data[value].min())) or 1.0
    gap, rows, previous = 14 / (height - FRAME - LEGEND) * span, [], -math.inf  # 14 pixels apart
    for row in ends.sort_values(value).to_dict("records"):
        at = max(level(row[value]), previous + gap)
        previous = at
        if at - level(row[value]) <= 2.1 * gap:
            rows.append({"date": row["date"], "method": row["method"], value: math.exp(at) if log else at})
    if not rows:
        return []
    text = alt.Chart(pd.DataFrame(rows)).mark_text(align="left", dx=6, color=p.ink, fontSize=12)
    return [text.encode(x="date:T", y=f"{value}:Q", text="method:N")]


def _crosshair(data, value: str, names: Sequence[str], label: str, fmt: str, p: Palette) -> alt.Chart:
    nearest = alt.selection_point(
        nearest=True, on="pointerover", clear="pointerout", fields=["date"], empty=False
    )
    tips = [alt.Tooltip("date:T", title="Date", format="%d %b %Y")]
    tips += [alt.Tooltip(f"{n}:Q", title=n, format=fmt) for n in names]
    return (
        alt.Chart(data)
        .transform_pivot("method", value=value, groupby=["date"])
        .mark_rule(color=p.second_ink, strokeWidth=1)
        .encode(x="date:T", tooltip=tips, opacity=alt.condition(nearest, alt.value(0.9), alt.value(0)))
        .add_params(nearest)
    )


# ------------------------------------------------------------------------------ one mark per method
def _method_axis(names: Sequence[str]) -> alt.Y:
    order = [m for m in METHODS if m in set(names)]
    axis = alt.Axis(ticks=False, domain=False, labelLimit=90, labelFlush=False)
    return alt.Y("method:N", sort=order, title=None, axis=axis)


def _row_axis(field: str, rows: Sequence[str]) -> alt.Y:
    axis = alt.Axis(ticks=False, domain=False, labelLimit=170, labelFlush=False)
    return alt.Y(f"{field}:N", sort=list(rows), title=None, axis=axis)


def dots(
    data: pd.DataFrame,
    p: Palette,
    *,
    title: str,
    label: str,
    fmt: str = ".2f",
    domain: tuple[float, float] | None = None,
) -> Figure:
    """A value with its interval per method. ``data``: method, value, low, high."""
    scale = alt.Scale(domain=list(domain), nice=False) if domain else alt.Scale()
    x = alt.X("value:Q", title=title, scale=scale, axis=alt.Axis(tickCount=7))
    y = _method_axis(data.method)
    colour = alt.Color("method:N", scale=colour_scale(p), legend=None)
    tips = [
        alt.Tooltip("method:N", title="Method"),
        alt.Tooltip("value:Q", title=label, format=fmt),
        alt.Tooltip("low:Q", title="95% interval, from", format=fmt),
        alt.Tooltip("high:Q", title="to", format=fmt),
    ]
    zero = alt.Chart(pd.DataFrame({"zero": [0.0]})).mark_rule(color=p.second_ink, strokeWidth=1)
    base = alt.Chart(data).encode(y=y, tooltip=tips)
    chart = alt.layer(
        zero.encode(x="zero:Q"),
        base.mark_rule(strokeWidth=2).encode(x=alt.X("low:Q", title=title), x2="high:Q", color=colour),
        base.mark_circle(size=110, opacity=1, stroke=p.surface, strokeWidth=2).encode(x=x, color=colour),
    )
    names = ", ".join(data.method)
    shown = {"value": label, "low": "95% interval, from", "high": "to"}
    table = data.rename(columns=shown)
    text = f"{label} with its 95% interval for {names}."
    chart = chart.properties(height=ROW * len(data) + FRAME)
    return Figure(chart, table, text, {n: fmt for n in shown.values()})


def bars(
    data: pd.DataFrame,
    p: Palette,
    *,
    title: str,
    label: str,
    fmt: str = ".1f",
    reference: Line | None = None,
    extra: Sequence[tuple[str, str, str]] = (),
) -> Figure:
    """One bar per method, its number at the tip. ``extra``: more tooltip fields (column, name, format)."""
    low, high = min(0.0, data.value.min()), max(0.0, data.value.max(), reference.value if reference else 0.0)
    pad = 0.14 * ((high - low) or 1.0)  # room for the numbers
    domain = [low - (pad if low < 0 else 0), high + (pad if high > 0 else 0)]
    x = alt.X("value:Q", title=title, scale=alt.Scale(domain=domain, nice=False), axis=alt.Axis(tickCount=5))
    tips = [alt.Tooltip("method:N", title="Method"), alt.Tooltip("value:Q", title=label, format=fmt)]
    tips += [alt.Tooltip(c, title=t, format=f) for c, t, f in extra]
    base = alt.Chart(data).encode(x=x, y=_method_axis(data.method), tooltip=tips)
    text = base.encode(text=alt.Text("value:Q", format=fmt))
    layers = [
        base.mark_bar(size=BAR, cornerRadiusEnd=4).encode(
            color=alt.Color("method:N", scale=colour_scale(p), legend=None)
        ),
        text.transform_filter(alt.datum.value >= 0).mark_text(align="left", dx=5, color=p.ink),
        text.transform_filter(alt.datum.value < 0).mark_text(align="right", dx=-5, color=p.ink),
    ]
    if reference is not None:
        mark = alt.Chart(pd.DataFrame({"value": [reference.value], "name": [reference.name]}))
        rule = mark.mark_rule(strokeDash=[6, 4], strokeWidth=1.5, color=p.second_ink)
        layers.append(rule.encode(x="value:Q", tooltip=["name:N", alt.Tooltip("value:Q", format=fmt)]))
        name = mark.mark_text(align="left", baseline="bottom", dx=4, dy=-2, color=p.second_ink)
        layers.append(name.encode(x="value:Q", y=alt.value(0), text="name:N"))
    chart = alt.layer(*layers).properties(height=ROW * len(data) + FRAME)
    shown = {"value": label} | {column: name for column, name, _ in extra}
    formats = {label: fmt} | {name: f for _, name, f in extra}
    table = data.rename(columns=shown)[["method", *shown.values()]]
    return Figure(chart, table, f"{label} for {', '.join(data.method)}.", formats)


# ------------------------------------------------------------------------------ tables as pictures
def heat(
    data: pd.DataFrame,
    p: Palette,
    *,
    row: str,
    column: str,
    rows: Sequence[str],
    columns: Sequence[str],
    label: str,
    fmt: str,
    diverging: bool,
    limit: float | None = None,
    marked: tuple[str, str] | None = None,
) -> Figure:
    """A cell per row and column with its number: blue to red around zero, or one hue from zero up.

    ``marked``: the row and the column of a cell that gets a frame (a chosen setting).
    """
    top = limit or float(data.value.abs().max()) or 1.0
    if diverging:
        stops, colours = [-top, 0.0, top], [p.loss, p.middle, p.gain]
    else:
        stops, colours = [0.0, top], list(p.ramp)
    scale = alt.Scale(domain=stops, range=colours, clamp=True, interpolate="rgb")
    drawn = data.assign(ink=[readable_on(blend(v, stops, colours)) for v in data.value])
    base = alt.Chart(drawn).encode(
        x=alt.X(
            f"{column}:N",
            sort=list(columns),
            scale=alt.Scale(domain=list(columns)),  # a column without any cell keeps its place
            title=None,
            axis=alt.Axis(
                orient="top",
                labelAngle=0,
                ticks=False,
                domain=False,
                labelFlush=False,
                labelOverlap=False,  # every column keeps its name, on a phone too
                labelFontSize=12 if max(map(len, columns)) <= 5 else 10,
            ),
        ),
        y=_row_axis(row, rows),
        tooltip=[
            alt.Tooltip(f"{row}:N", title=row.capitalize()),
            alt.Tooltip(f"{column}:N", title=column.capitalize()),
            alt.Tooltip("value:Q", title=label, format=fmt),
        ],
    )
    layers = [
        base.mark_rect(stroke=p.surface, strokeWidth=2, cornerRadius=3).encode(
            color=alt.Color("value:Q", scale=scale, legend=None)
        ),
        base.mark_text(fontSize=12).encode(
            text=alt.Text("value:Q", format=fmt), color=alt.Color("ink:N", scale=None)
        ),
    ]
    if marked is not None:
        chosen = (alt.datum[row] == marked[0]) & (alt.datum[column] == marked[1])
        frame = base.transform_filter(chosen).mark_rect(fillOpacity=0, stroke=p.ink, strokeWidth=2)
        layers.append(frame)
    chart = alt.layer(*layers).resolve_scale(color="independent")
    chart = chart.properties(height=ROW * len(rows) + FRAME // 2)
    table = data.pivot(index=row, columns=column, values="value").reindex(list(rows))[list(columns)]
    table.columns.name = None
    formats = {c: fmt for c in columns}
    return Figure(chart, table.reset_index(), f"{label} by {row} and {column}.", formats)


def steps(
    data: pd.DataFrame, p: Palette, *, title: str, label: str, fmt: str = "+,.1f", tip: str = "+,.0f"
) -> Figure:
    """A bridge: each bar starts where the one before ends. ``data``: step, value, kind (change or total).

    ``tip``: how the number beside a bar is written; one that rounds to zero is written without a sign.
    """
    rows, level = [], 0.0
    for r in data.to_dict("records"):
        start = 0.0 if r["kind"] == "total" else level
        end = r["value"] if r["kind"] == "total" else level + r["value"]
        level = end
        sign = "total" if r["kind"] == "total" else ("gain" if r["value"] >= 0 else "loss")
        said = format(r["value"], tip).replace("-", "−")
        said = said if any(c in "123456789" for c in said) else said.lstrip("+−")
        rows.append(r | {"start": start, "end": end, "sign": sign, "tip": max(start, end), "said": said})
    frame = pd.DataFrame(rows)
    low, high = min(frame.start.min(), frame.end.min(), 0), max(frame.start.max(), frame.end.max(), 0)
    pad = 0.14 * ((high - low) or 1.0)
    scale = alt.Scale(domain=[low - 0.03 * (high - low), high + pad], nice=False)
    base = alt.Chart(frame).encode(
        y=_row_axis("step", list(data.step)),
        tooltip=[alt.Tooltip("step:N", title="Part"), alt.Tooltip("value:Q", title=label, format=fmt)],
    )
    colour = alt.Scale(domain=["gain", "loss", "total"], range=[p.gain, p.loss, p.total])
    legend = alt.Legend(title=None, orient="top", direction="horizontal")
    chart = alt.layer(
        base.mark_bar(size=BAR, cornerRadius=2).encode(
            x=alt.X("start:Q", title=title, scale=scale, axis=alt.Axis(tickCount=6)),
            x2="end:Q",
            color=alt.Color("sign:N", scale=colour, legend=legend),
        ),
        base.mark_text(align="left", dx=5, color=p.ink).encode(x=alt.X("tip:Q", title=title), text="said:N"),
    ).properties(height=ROW * len(data) + FRAME + LEGEND // 2)
    table = data[["step", "value"]].rename(columns={"value": label})
    return Figure(chart, table, f"{label}: " + ", ".join(data.step) + ".", {label: ".1f"})


# ------------------------------------------------------------------------------ one method in detail
def histogram(
    values: pd.Series,
    method: str,
    p: Palette,
    *,
    title: str,
    label: str,
    marks: Sequence[Line],
    bins: int = 40,
) -> Figure:
    counts = pd.cut(values, bins=bins)
    grouped = values.groupby(counts, observed=False).size()
    data = pd.DataFrame(
        {
            "low": [i.left for i in grouped.index],
            "high": [i.right for i in grouped.index],
            "weeks": grouped.to_numpy(),
        }
    )
    colour = dict(zip(METHODS, p.methods, strict=True))[method]
    bar = (
        alt.Chart(data)
        .mark_bar(color=colour, stroke=p.surface, strokeWidth=1)
        .encode(
            x=alt.X("low:Q", bin="binned", title=title, axis=alt.Axis(format="%", tickCount=8)),
            x2="high:Q",
            y=alt.Y("weeks:Q", title="weeks"),
            tooltip=[
                alt.Tooltip("low:Q", title="From", format=".1%"),
                alt.Tooltip("high:Q", title="to", format=".1%"),
                alt.Tooltip("weeks:Q", title="Weeks"),
            ],
        )
    )
    top = float(data.weeks.max())
    names = pd.DataFrame(
        {
            "value": [m.value for m in marks],
            "name": [f"{m.name}: {m.value:.1%}".replace("-", "−") for m in marks],
            "at": [top * (1 - 0.1 * i) for i in range(len(marks))],  # one below the other
        }
    )
    rule = (
        alt.Chart(names).mark_rule(strokeDash=[6, 4], strokeWidth=1.5, color=p.second_ink).encode(x="value:Q")
    )
    place = {"align": "left", "dx": 5, "fontSize": 12}
    text = alt.Chart(names).encode(x="value:Q", y=alt.Y("at:Q", title="weeks"), text="name:N")
    written = [  # with a rim in the colour of the page, since a name can cross the line of another
        text.mark_text(**place, stroke=p.surface, strokeWidth=4, strokeJoin="round"),
        text.mark_text(**place, color=p.ink),
    ]
    chart = alt.layer(bar, rule, *written).properties(height=280)
    text = f"{label}: histogram of {int(data.weeks.sum())} weeks of {method}."
    return Figure(chart, data, text, {"low": ".1%", "high": ".1%"})


def losses_against_var(
    data: pd.DataFrame,
    method: str,
    p: Palette,
    *,
    window: tuple[pd.Timestamp, pd.Timestamp] | None = None,
    height: int = 300,
) -> Figure:
    """The loss of each week (dots) beside the 95% VaR predicted when the book was chosen (line)."""
    if window is not None:
        data = data[data.date.between(*window)]
    kinds = ["below the predicted VaR", "above it"]
    data = data.assign(kind=[kinds[int(e)] for e in data.exceeds])
    colour = dict(zip(METHODS, p.methods, strict=True))[method]
    scale = alt.Scale(domain=kinds, range=[p.total, p.loss])
    shapes = alt.Scale(domain=kinds, range=["circle", "triangle-up"])
    legend = alt.Legend(title=None, orient="top", labelLimit=0)
    x = _time_axis(data.date.min(), data.date.max())
    y = alt.Y(
        "loss:Q", title="weekly loss, share of NAV", axis=alt.Axis(format="%", minExtent=AXIS, maxExtent=AXIS)
    )
    tips = [
        alt.Tooltip("date:T", title="Decision", format="%d %b %Y"),
        alt.Tooltip("loss:Q", title="Loss", format=".2%"),
        alt.Tooltip("var:Q", title="Predicted VaR", format=".2%"),
    ]
    dots_ = (
        alt.Chart(data)
        .mark_point(size=42, opacity=0.9, filled=True)
        .encode(
            x=x,
            y=y,
            color=alt.Color("kind:N", scale=scale, legend=legend),
            shape=alt.Shape("kind:N", scale=shapes, legend=legend),  # not by colour alone
            tooltip=tips,
        )
    )
    line = (
        alt.Chart(data)
        .mark_line(strokeWidth=2, color=colour, interpolate="step-after")
        .encode(x=x, y=alt.Y("var:Q", title="weekly loss, share of NAV"))
    )
    chart = alt.layer(dots_, line).properties(height=height)
    table = data[["date", "loss", "var", "exceeds"]]
    text = f"Weekly losses of {method} and its predicted VaR."
    return Figure(chart, table, text, {"loss": ".2%", "var": ".2%"})
