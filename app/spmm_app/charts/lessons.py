"""The figures that explain a notion or one decision (memo 18 §5). Same rules as ``figures.py``."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import altair as alt
import numpy as np
import pandas as pd

from .figures import FRAME, LEGEND, ROW, Figure, Line, _row_axis, _time_axis
from .palette import METHODS, Palette, slots, tint
from .studies import THIN, _legend, number

HELD, BROKEN = "all limits hold", "a limit breaks"
BEFORE, AFTER = "before the decision", "after it"


# ------------------------------------------------------------------------------ calendar
def periods(data: pd.DataFrame, stress: pd.DataFrame, p: Palette) -> Figure:
    """The three periods, and the stress weeks under them. ``data``: period, start, end, decisions."""
    names = list(data.period)
    colours = [p.total, *slots(p, 2)]
    rows = ["period", "stress weeks"]
    y = _row_axis("row", rows)
    x = _time_axis(data.start.min(), data.end.max())
    x.scale = alt.Scale(nice=False)  # the bars fill the axis; Vega-Lite warns when bars repeat a domain
    shown = data.assign(row=rows[0], middle=data.start + (data.end - data.start) / 2)
    base = alt.Chart(shown).encode(y=y)
    tips = [
        alt.Tooltip("period:N", title="Period"),
        alt.Tooltip("start:T", title="From", format="%d %b %Y"),
        alt.Tooltip("end:T", title="to", format="%d %b %Y"),
        alt.Tooltip("decisions:Q", title="Weekly decisions"),
    ]
    bar = base.mark_bar(size=26, cornerRadius=3, stroke=p.surface, strokeWidth=2).encode(
        x=_named(x, "start:T"),
        x2="end:T",
        color=alt.Color("period:N", scale=alt.Scale(domain=names, range=colours), legend=None),
        tooltip=tips,
    )
    name = base.mark_text(dy=-24, color=p.ink, fontSize=12).encode(x=_named(x, "middle:T"), text="period:N")
    layers = [bar, name]
    if len(stress):
        weeks = stress.assign(row=rows[1])
        layers.append(
            alt.Chart(weeks)
            .mark_bar(size=20, color=p.loss)
            .encode(
                y=y,
                x=_named(x, "start:T"),
                x2="end:T",
                tooltip=[
                    alt.Tooltip("start:T", title="Stress from", format="%d %b %Y"),
                    alt.Tooltip("end:T", title="to", format="%d %b %Y"),
                ],
            )
        )
    chart = alt.layer(*layers).properties(height=62 * 2 + FRAME // 2)
    text = "The three periods of the study and the stress weeks: " + ", ".join(
        f"{r.period} {r.start:%Y} to {r.end:%Y}" for r in data.itertuples()
    )
    return Figure(chart, data, text + ".", {"decisions": ",d"})


def _named(x: alt.X, field: str) -> alt.X:
    copy = x.copy()
    copy.shorthand = field
    return copy


# ------------------------------------------------------------------------------ one decision
def book(data: pd.DataFrame, method: str, p: Palette) -> Figure:
    """Each position before (diamond) and after (dot). ``data``: ticker, class, before, after, trade."""
    order = data.assign(size=data.after.abs()).sort_values("after", ascending=False, kind="stable")
    rows = list(order.ticker)
    colour = dict(zip(METHODS, p.methods, strict=True))[method]
    axis = alt.Axis(ticks=False, domain=False, labelFlush=False, labelFontSize=11, labelOverlap=False)
    y = alt.Y("ticker:N", sort=rows, title=None, axis=axis)
    ends = data[["before", "after"]].to_numpy()
    low, high = min(0.0, float(ends.min())), max(0.0, float(ends.max()))
    pad = 0.06 * ((high - low) or 1.0)
    scale = alt.Scale(domain=[low - pad, high + pad], nice=False)
    title = "position, multiples of NAV"
    tips = [
        alt.Tooltip("ticker:N", title="Instrument"),
        alt.Tooltip("class:N", title="Class"),
        alt.Tooltip("before:Q", title="Before", format="+.3f"),
        alt.Tooltip("after:Q", title="After", format="+.3f"),
        alt.Tooltip("trade:Q", title="Trade", format="+.3f"),
    ]
    base = alt.Chart(data).encode(y=y, tooltip=tips)
    long = data.melt(["ticker", "class", "trade"], ["before", "after"], "when", "position")
    long["when"] = long.when.map({"before": BEFORE, "after": AFTER})
    scale_when = alt.Scale(domain=[BEFORE, AFTER], range=[p.second_ink, colour])
    legend = _legend([BEFORE, AFTER])
    points = (
        alt.Chart(long)
        .mark_point(size=75, filled=True, opacity=1)
        .encode(
            y=y,
            x=alt.X("position:Q", title=title, scale=scale, axis=alt.Axis(tickCount=6)),
            color=alt.Color("when:N", scale=scale_when, sort=[BEFORE, AFTER], legend=legend),
            shape=alt.Shape(
                "when:N",
                scale=alt.Scale(domain=[BEFORE, AFTER], range=["diamond", "circle"]),
                sort=[BEFORE, AFTER],
                legend=legend,
            ),
            tooltip=[
                alt.Tooltip("ticker:N", title="Instrument"),
                alt.Tooltip("when:N", title="When"),
                alt.Tooltip("position:Q", title="Position", format="+.3f"),
                alt.Tooltip("trade:Q", title="Trade", format="+.3f"),
            ],
        )
    )
    zero = alt.Chart(pd.DataFrame({"zero": [0.0]})).mark_rule(color=p.second_ink, strokeWidth=1)
    path = base.mark_rule(strokeWidth=2, color=tint(colour, p, 0.55)).encode(
        x=alt.X("before:Q", title=title, scale=scale), x2="after:Q"
    )
    chart = alt.layer(zero.encode(x="zero:Q"), path, points)
    chart = chart.properties(height=THIN * len(rows) + FRAME + LEGEND // 2)
    formats = {c: "+.3f" for c in ("before", "after", "trade")}
    return Figure(
        chart, order.drop(columns="size"), f"Positions of {method} before and after one decision.", formats
    )


def scenario_losses(
    loss: np.ndarray,
    broken: np.ndarray,
    p: Palette,
    *,
    marks: Sequence[Line],
    bins: int = 24,
) -> Figure:
    """How many scenarios give which weekly loss, those that break a limit in another colour."""
    edges = np.histogram_bin_edges(loss, bins=bins)
    rows = []
    for name, chosen in ((HELD, ~broken), (BROKEN, broken)):
        counts, _ = np.histogram(loss[chosen], bins=edges)
        rows += [(name, a, b, int(c)) for a, b, c in zip(edges[:-1], edges[1:], counts, strict=True)]
    data = pd.DataFrame(rows, columns=["series", "low", "high", "scenarios"])
    names = [HELD, BROKEN] if broken.any() else [HELD]
    data = data[data.series.isin(names)]
    # stacked by hand: Vega-Lite does not stack a bar that has two ends
    data["base"] = data.groupby("low").scenarios.cumsum() - data.scenarios
    data["top"] = data["base"] + data.scenarios
    title = "loss of the week, share of NAV (a gain is negative)"
    room = 0.04 * float(np.ptp(edges))
    end = max(float(edges[-1]), max((m.value for m in marks), default=-np.inf))
    scale = alt.Scale(domain=[float(edges[0]) - room, end + room], nice=False)
    x = alt.X(
        "low:Q",
        title=title,
        scale=scale,
        axis=alt.Axis(format=".0%" if np.ptp(loss) > 0.05 else ".1%", tickCount=7),
    )
    colour = alt.Scale(domain=[HELD, BROKEN], range=[p.total, p.loss])
    bars = (
        alt.Chart(data[data.scenarios > 0])
        .mark_rect(stroke=p.surface, strokeWidth=1)
        .encode(
            x=x,
            x2="high:Q",
            y=alt.Y("base:Q", title="scenarios", axis=alt.Axis(format=",d", tickCount=5)),
            y2="top:Q",
            color=alt.Color("series:N", scale=colour, sort=names, legend=_legend(names)),
            tooltip=[
                alt.Tooltip("series:N", title="Scenarios"),
                alt.Tooltip("scenarios:Q", title="Number"),
                alt.Tooltip("low:Q", title="Loss from", format=".2%"),
                alt.Tooltip("high:Q", title="to", format=".2%"),
            ],
        )
    )
    height = float(data.top.max())
    marks = sorted(marks, key=lambda m: -m.value)
    tops = [height * (1.0 - 0.13 * i) for i in range(len(marks))]
    lines = pd.DataFrame(
        {
            "value": [m.value for m in marks],
            "name": [f"{m.name} {number(100 * m.value, '.2f')}%" for m in marks],
            "top": tops,
            "at": [top - 0.05 * height for top in tops],
            "foot": 0.0,
        }
    )
    layers = [bars]
    if len(lines):
        # every name is on the left of its line, because a phone has no room on the right; a line ends
        # under the names of the lines on its right, so it crosses none of them
        rule = alt.Chart(lines).mark_rule(strokeDash=[6, 4], strokeWidth=1.5, color=p.ink)
        layers.append(rule.encode(x="value:Q", y="foot:Q", y2="top:Q"))
        text = alt.Chart(lines).encode(x="value:Q", y="at:Q", text="name:N")
        place = {"align": "right", "dx": -5, "fontSize": 12}
        layers.append(text.mark_text(**place, stroke=p.surface, strokeWidth=4, strokeJoin="round"))
        layers.append(text.mark_text(**place, color=p.ink))
    chart = alt.layer(*layers).properties(height=280)
    table = data[["series", "low", "high", "scenarios"]].reset_index(drop=True)
    said = f"Weekly loss in {len(loss)} scenarios; {int(broken.sum())} of them break a limit."
    return Figure(chart, table, said, {"low": ".2%", "high": ".2%"})


def shares(
    data: pd.DataFrame,
    p: Palette,
    *,
    name: str,
    title: str,
    label: str,
    limit: Line | None = None,
    fmt: str = ".0%",
) -> Figure:
    """Two bars per row, before and after. ``data``: ``name``, before, after."""
    rows = list(data[name])
    long = data.melt([name], ["before", "after"], "when", "value")
    long["when"] = long.when.map({"before": BEFORE, "after": AFTER})
    top = max(float(long.value.max()), limit.value if limit else 0.0) * 1.18
    colours = alt.Scale(
        domain=[BEFORE, AFTER], range=[p.muted if p.surface == "#ffffff" else p.total, p.gain]
    )
    bar = (
        alt.Chart(long)
        .mark_bar(size=9, cornerRadiusEnd=3)
        .encode(
            y=_row_axis(name, rows),
            yOffset=alt.YOffset("when:N", sort=[BEFORE, AFTER]),
            x=alt.X(
                "value:Q",
                title=title,
                scale=alt.Scale(domain=[0, top], nice=False),
                axis=alt.Axis(format=fmt, tickCount=5),
            ),
            color=alt.Color("when:N", scale=colours, sort=[BEFORE, AFTER], legend=_legend([BEFORE, AFTER])),
            tooltip=[
                alt.Tooltip(f"{name}:N", title=name.capitalize()),
                alt.Tooltip("when:N", title="When"),
                alt.Tooltip("value:Q", title=label, format=".1%"),
            ],
        )
    )
    layers = [bar]
    if limit is not None:
        mark = alt.Chart(pd.DataFrame({"value": [limit.value], "name": [limit.name]}))
        layers.append(
            mark.mark_rule(strokeDash=[6, 4], strokeWidth=1.5, color=p.second_ink).encode(
                x="value:Q", tooltip=["name:N"]
            )
        )
    chart = alt.layer(*layers).properties(height=ROW * len(rows) + FRAME + LEGEND)
    return Figure(chart, data, f"{label} before and after the decision.", {"before": ".1%", "after": ".1%"})


# ------------------------------------------------------------------------------ information
def levels(data: pd.DataFrame, p: Palette, *, title: str, label: str, fmt: str = ".1f") -> Figure:
    """One bar per name, the number at the tip. ``data``: name, value (all of one sign or zero)."""
    rows = list(data.name)
    low, high = min(0.0, float(data.value.min())), max(0.0, float(data.value.max()))
    pad = 0.24 * ((high - low) or 1.0)
    scale = alt.Scale(domain=[low - (pad if low < 0 else 0), high + (pad if high > 0 else 0)], nice=False)
    shown = data.assign(said=[number(v, fmt) for v in data.value])
    axis = alt.Axis(ticks=False, domain=False, labelLimit=190, labelFlush=False)
    base = alt.Chart(shown).encode(
        x=alt.X("value:Q", title=title, scale=scale, axis=alt.Axis(format=",d", tickCount=5)),
        y=alt.Y("name:N", sort=rows, title=None, axis=axis),
        tooltip=[alt.Tooltip("name:N", title="Value"), alt.Tooltip("value:Q", title=label, format=",.3f")],
    )
    text = base.encode(text="said:N")
    chart = alt.layer(
        base.mark_bar(size=18, cornerRadiusEnd=4, color=p.gain),
        text.transform_filter(alt.datum.value >= 0).mark_text(align="left", dx=5, color=p.ink),
        text.transform_filter(alt.datum.value < 0).mark_text(align="right", dx=-5, color=p.ink),
    ).properties(height=ROW * len(rows) + FRAME)
    return Figure(chart, data, f"{label}: " + ", ".join(rows) + ".", {"value": ",.3f"})


# ------------------------------------------------------------------------------ tree
STATES = {"today": "today", "calm": "calm week", "stress": "stress week"}


def tree(nodes: pd.DataFrame, links: pd.DataFrame, p: Palette, says: Mapping[int, str]) -> Figure:
    """A scenario tree from left to right, one mark per decision. ``says``: week -> name of the column."""
    names = list(STATES.values())
    colours = [p.ink, slots(p, 1)[0], p.loss]
    legend = _legend(names)
    legend.symbolStrokeWidth = 0  # the rim of the marks would hide a small symbol
    data = nodes.assign(kind=nodes.state.map(STATES))
    last = int(nodes.week.max())
    x = alt.X("week:Q", scale=alt.Scale(domain=[-0.35, last + 0.35], nice=False), axis=None)
    y = alt.Y("place:Q", scale=alt.Scale(domain=[-0.04, 1.14], nice=False), axis=None)
    branch = (
        alt.Chart(links)
        .mark_rule(strokeWidth=1.5, color=p.total)
        .encode(x=x, y=y, x2="week2:Q", y2=alt.Y2("place2:Q"))
    )
    dot = (
        alt.Chart(data)
        .mark_point(size=170, filled=True, opacity=1, stroke=p.surface, strokeWidth=2)
        .encode(
            x=x,
            y=y,
            color=alt.Color(
                "kind:N", scale=alt.Scale(domain=names, range=colours), sort=names, legend=legend
            ),
            shape=alt.Shape(
                "kind:N",
                scale=alt.Scale(domain=names, range=["square", "circle", "triangle-up"]),
                sort=names,
                legend=legend,
            ),
            tooltip=[
                alt.Tooltip("kind:N", title="Node"),
                alt.Tooltip("week:Q", title="Week"),
                alt.Tooltip("paths:Q", title="Paths that share its decision"),
            ],
        )
    )
    heads = pd.DataFrame({"week": list(says), "name": list(says.values()), "place": 1.1})
    head = alt.Chart(heads).mark_text(color=p.ink, fontSize=12).encode(x=x, y=y, text="name:N")
    chart = alt.layer(branch, dot, head).properties(height=330 + LEGEND // 2)
    table = nodes[["node", "week", "state", "paths"]]
    return Figure(chart, table, f"A scenario tree with {len(nodes)} nodes over {last} weeks.")
