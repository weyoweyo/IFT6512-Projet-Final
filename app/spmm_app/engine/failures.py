"""A solver that gives up is an answer for the visitor, not a crash of the page."""

from __future__ import annotations

from contextlib import contextmanager

from spmm.models.solve import SolverError

from ..ports import PortError


@contextmanager
def said_plainly():
    try:
        yield
    except SolverError as exc:
        raise PortError(f"the solver found no answer ({exc})") from exc
