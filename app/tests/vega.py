"""Reads a Vega-Lite specification in the tests of the charts."""

from __future__ import annotations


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
