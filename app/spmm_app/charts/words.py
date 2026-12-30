"""A finished chart in the other language: its titles, tooltips and categories, and nothing else.

The charts are drawn in English. A word can stand in a title, in the data (a category), in the order of
an axis or in a condition on the data, and must change in all of them together, or a colour or a sort
would lose its category. Numbers, dates, column names and marks are not touched.
"""

from __future__ import annotations

import re
from collections.abc import Callable

import altair as alt

SAID = {"title", "text", "domain", "sort", "values", "datum", "value", "equal", "oneOf"}  # hold words
CONDITIONS = {"filter", "test", "expr", "labelExpr", "calculate"}  # hold quoted words
QUOTED = re.compile(r"'((?:[^'\\]|\\.)*)'|\"((?:[^\"\\]|\\.)*)\"")


def translated(chart: alt.TopLevelMixin, word: Callable[[str], str]) -> dict:
    """The Vega-Lite specification of the chart, with every word passed through ``word``."""
    with alt.data_transformers.enable("default", max_rows=None):
        spec = chart.to_dict()
    data = spec.pop("datasets", {})
    columns = {name for rows in data.values() for row in rows[:1] for name in row}
    out = _walk(spec, word, columns)
    out["datasets"] = {
        name: [{k: word(v) if isinstance(v, str) else v for k, v in row.items()} for row in rows]
        for name, rows in data.items()
    }
    return out


def _walk(node, word: Callable[[str], str], columns: set[str], key: str = ""):
    if isinstance(node, dict):
        out = {k: _walk(v, word, columns, k) for k, v in node.items()}
        field = node.get("field")
        if isinstance(field, str) and "type" in node:
            name = field.replace("\\", "")
            if word(name) != name:
                if key == "tooltip":  # without a title it shows the column
                    out.setdefault("title", word(name))
                if name not in columns:  # a column that the chart itself makes from the categories
                    out["field"] = word(name)
        return out
    if isinstance(node, list):
        return [_walk(v, word, columns, key) for v in node]
    if isinstance(node, str) and key in SAID:
        return word(node)
    if isinstance(node, str) and key in CONDITIONS:
        return QUOTED.sub(lambda m: f"'{word(m[1] or m[2] or '')}'", node)
    return node
