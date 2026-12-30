"""The one place where adapters are created. A page asks here for a port, never for an adapter."""

from __future__ import annotations

from functools import cache

from .ports import Decisions


@cache
def decisions() -> Decisions:
    from .engine import EngineAdapter  # the adapter module is cheap; spmm itself loads on first use

    return EngineAdapter()


@cache
def build_info():
    """Which commit the running files come from (read once)."""
    from . import runtime

    return runtime.build()
