"""The figure of the lab that compares several books in the same scenarios. Same rules as ``figures.py``."""

from __future__ import annotations

import altair as alt
import numpy as np
import pandas as pd

from .figures import FRAME, LEGEND, ROW, Figure, _row_axis
from .lessons import BROKEN, HELD
from .palette import Palette
from .studies import _legend

BELOW = 90  # pixels of the legend under the chart, with its two rows
MEAN, TAIL = "mean of all scenarios", "CVaR, the mean of the largest losses"


def _below(names: list[str]) -> alt.Legend:
    """A second legend, under the chart: beside the first one it would be cut on a phone."""
    legend = _legend(names).copy()
    legend.orient, legend.columns = "bottom", 1
    return legend


def outcomes(data: pd.DataFrame, tails: pd.DataFrame, p: Palette) -> Figure:
    """Each scenario as a stroke, one row per book, with the mean and the CVaR of the row.

    ``data``: method, scenario, loss, broken. ``tails``: method, mean, cvar.
    """
    rows = list(dict.fromkeys(data.method))
    y = _row_axis("method", rows)
    low, high = min(0.0, float(data.loss.min())), max(0.0, float(tails.cvar.max()), float(data.loss.max()))
    room = 0.04 * ((high - low) or 1.0)
    x = alt.X(
        "loss:Q",
        title="loss of the week, share of NAV (a gain is negative)",
        scale=alt.Scale(domain=[low - room, high + room], nice=False),
        axis=alt.Axis(format=".0%" if high - low > 0.05 else ".1%", tickCount=7),
    )
    drawn = data.assign(series=np.where(data.broken, BROKEN, HELD))
    names = [HELD, BROKEN] if data.broken.any() else [HELD]
    colour = alt.Scale(domain=[HELD, BROKEN], range=[p.total, p.loss])
    strokes = (
        alt.Chart(drawn)
        .mark_tick(thickness=1.5, size=18, opacity=0.7)
        .encode(
            x=x,
            y=y,
            color=alt.Color("series:N", scale=colour, sort=names, legend=_legend(names)),
            tooltip=[
                alt.Tooltip("method:N", title="Book of"),
                alt.Tooltip("scenario:Q", title="Scenario"),
                alt.Tooltip("loss:Q", title="Loss", format=".2%"),
                alt.Tooltip("series:N", title="Limits"),
            ],
        )
    )
    long = tails.melt("method", ["mean", "cvar"], "what", "loss")
    long["what"] = long.what.map({"mean": MEAN, "cvar": TAIL})
    marks = (
        alt.Chart(long)
        .mark_point(size=100, filled=True, opacity=1, color=p.ink)
        .encode(
            x=x,
            y=y,
            shape=alt.Shape(
                "what:N",
                scale=alt.Scale(domain=[MEAN, TAIL], range=["circle", "diamond"]),
                sort=[MEAN, TAIL],
                legend=_below([MEAN, TAIL]),
            ),
            tooltip=[
                alt.Tooltip("method:N", title="Book of"),
                alt.Tooltip("what:N", title="What"),
                alt.Tooltip("loss:Q", title="Loss", format=".2%"),
            ],
        )
    )
    chart = alt.layer(strokes, marks).properties(height=ROW * len(rows) + FRAME + LEGEND + BELOW)
    formats = {c: ".2%" for c in ("mean", "var", "cvar")} | {c: ".0%" for c in ("broken", "stuck")}
    return Figure(chart, tails, "Loss of each book in each scenario of the week.", formats)
