"""Trading calendar, decision days, execution days and periods (spec 01 §4, spec 15 §1)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

BURN_IN, VALIDATION, TEST = "burn-in", "validation", "test"


def decision_days(
    dates: pd.DatetimeIndex, start: str | pd.Timestamp, end: str | pd.Timestamp
) -> pd.DatetimeIndex:
    """For each ISO week, the last trading day that is a Monday, Tuesday or Wednesday.

    [IR §2.2] "Every Wednesday after the US close"; when Wednesday is a holiday the
    decision moves to the last earlier trading day of the same week.
    """
    d = dates[(dates >= pd.Timestamp(start)) & (dates <= pd.Timestamp(end))]
    early = d[d.day_of_week <= 2]
    iso = early.isocalendar()
    grouped = pd.Series(early, index=early).groupby([iso["year"].to_numpy(), iso["week"].to_numpy()]).max()
    return pd.DatetimeIndex(sorted(grouped.to_numpy()))


@dataclass(frozen=True)
class Calendar:
    """Decision and execution days on the trading calendar.

    Attributes
    ----------
    dates : all trading days of the panel (including the warm-up history).
    decision : decision days t_j from the sample start.
    dec_pos, exe_pos : positions of t_j and of the execution day x_j in ``dates``
        (``exe_pos = -1`` when the execution day is outside the panel).
    period : "burn-in", "validation" or "test", by the execution day (spec 15 §1).
    """

    dates: pd.DatetimeIndex
    decision: pd.DatetimeIndex
    dec_pos: np.ndarray
    exe_pos: np.ndarray
    period: np.ndarray

    @classmethod
    def build(
        cls, dates: pd.DatetimeIndex, start: str, end: str, validation_start: str, test_start: str
    ) -> Calendar:
        dec = decision_days(dates, start, end)
        dec_pos = dates.get_indexer(dec)
        exe_pos = np.where(dec_pos + 1 < len(dates), dec_pos + 1, -1)
        exe_dates = pd.DatetimeIndex([dates[p] if p >= 0 else pd.NaT for p in exe_pos])
        period = np.where(
            exe_dates < pd.Timestamp(validation_start),
            BURN_IN,
            np.where(exe_dates < pd.Timestamp(test_start), VALIDATION, TEST),
        )
        period = np.where(exe_pos < 0, TEST, period)
        return cls(dates=dates, decision=dec, dec_pos=dec_pos, exe_pos=exe_pos, period=period)

    def __len__(self) -> int:
        return len(self.decision)

    def has_complete_week(self) -> np.ndarray:
        """True for decisions whose holding week x_j -> x_{j+1} is inside the panel."""
        nxt = np.append(self.exe_pos[1:], -1)
        return (self.exe_pos >= 0) & (nxt >= 0)

    def index_of(self, day: str | pd.Timestamp) -> int:
        """Index j of a decision day."""
        j = self.decision.get_indexer([pd.Timestamp(day)])[0]
        if j < 0:
            raise KeyError(f"{day} is not a decision day")
        return int(j)

    def first_on_or_after(self, day: str | pd.Timestamp) -> int:
        return int(self.decision.searchsorted(pd.Timestamp(day)))

    def traded(self, name: str) -> np.ndarray:
        """Indices j of the decisions traded in a period (spec 15 §1).

        Validation trades its 365 decisions; the last one (2019-12-24) is held until
        the run stops at the close of 2019-12-31. In the test period a decision
        without a complete week (2026-10-28) is not traded.
        """
        m = (self.period == name) & (self.exe_pos >= 0)
        if name == TEST:
            m &= self.has_complete_week()
        return np.flatnonzero(m)

    def weeks(self, name: str) -> np.ndarray:
        """Indices j whose complete holding week x_j -> x_{j+1} lies inside the period.

        364 weeks in validation and 356 in test (spec 15 §1).
        """
        nxt_same = np.append(self.period[1:] == self.period[:-1], False)
        return np.flatnonzero((self.period == name) & self.has_complete_week() & nxt_same)
