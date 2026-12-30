"""The one place where adapters are created. A page asks here for a port, never for an adapter."""

from __future__ import annotations

from functools import cache

from .ports import Decisions, Results


@cache
def decisions() -> Decisions:
    from .engine import EngineAdapter  # the adapter module is cheap; spmm itself loads on first use

    return EngineAdapter(store=results())


def decisions_with(panel: bytes) -> Decisions:
    """An engine on the content of a visitor's file. The page keeps it for that visitor's session."""
    from .engine import EngineAdapter

    return EngineAdapter(store=results(), panel=panel)


@cache
def results() -> Results:
    from .bundle import BundleAdapter

    return BundleAdapter()


@cache
def build_info():
    """Which commit the running files come from (read once)."""
    from . import runtime

    return runtime.build()
