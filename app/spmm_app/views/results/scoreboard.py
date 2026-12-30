"""Scoreboard: what each method earned, at what risk and at what cost."""

from __future__ import annotations

import streamlit as st

from ...charts import figures
from ...content.methods import METHODS, NAMES, PERIOD_NAMES
from ...services import quoted
from ...services import results as saved
from ...services import statistics as stat
from .. import links
from . import parts

SHARPE_DOMAIN = (-1.6, 1.6)  # the same for the two periods, so that they can be compared by eye

# column -> number format, title, meaning
RETURN_AND_RISK = {
    "method": (None, "Method", ""),
    "return": (".1%", "Return", "Compounded net return per year, after all trading costs"),
    "excess": (".1%", "Over cash", "Return minus the return of Treasury bills over the same period"),
    "sharpe": (".2f", "Sharpe", "Mean weekly return over cash divided by its standard deviation, per year"),
    "interval": (None, "95% interval", "Interval of the Sharpe ratio, robust to serial correlation"),
    "volatility": (".1%", "Volatility", "Standard deviation of the weekly returns, per year"),
    "max_drawdown": (".1%", "Max drawdown", "Largest fall of the NAV from a past peak, week to week"),
    "cvar95": (".1%", "Weekly CVaR", "Mean loss of the worst 5% of weeks"),
}
TRADING_AND_LIMITS = {
    "method": (None, "Method", ""),
    "turnover": (".1f", "Turnover", "Sum of all trades of a year, in multiples of the NAV"),
    "costs": (".1%", "Costs", "Spread, fees, market impact, futures rolls and short-sale fee, per year"),
    "leverage": (".2f", "Leverage", "Mean risk-weighted leverage after trading; the limit is 4"),
    "breach": (
        ".1%",
        "Weeks above a limit",
        "Share of the weeks that start with the book above a risk limit",
    ),
    "almost_cash": (
        ".1%",
        "Weeks almost in cash",
        f"Share of the weeks with a leverage below {saved.ALMOST_CASH:g}: the method takes almost no risk",
    ),
}


def render() -> None:
    st.title("Scoreboard")
    st.markdown("What did each method earn, at what risk and at what cost?")
    c = parts.controls(time_axis=False, highlight=False)
    _tiles(c)

    board = saved.scoreboard(c.results, c.period, c.methods)
    board["interval"] = [_interval(a, b) for a, b in zip(board.low, board.high, strict=True)]
    st.subheader("Return and risk")
    st.caption(" · ".join(f"**{m}** {NAMES[m]}" for m in c.methods))
    _board(board, RETURN_AND_RISK, f"return_and_risk_{c.period}")
    st.subheader("Trading and limits")
    _board(board, TRADING_AND_LIMITS, f"trading_and_limits_{c.period}")

    st.caption(
        "Costs are constants set by hand, and the instruments were chosen in 2026. Two changes of futures "
        f"contracts were missed ({quoted.FROM_REPORT['missed_when'][0]}): false losses that cost B2, SP and "
        f"CC {quoted.FROM_REPORT['missed_cost'][0]} of the NAV in validation, and do not change their order."
    )
    links.to("data", "What is weak in the data")

    st.subheader("How sure are the Sharpe ratios?")
    st.markdown(_verdict(c.results))
    cells = st.columns(2, gap="large")
    for cell, period in zip(cells, PERIOD_NAMES, strict=True):
        fig = figures.dots(
            saved.sharpe_dots(c.results, period, c.methods),
            c.p,
            title="Sharpe ratio per year",
            label="Sharpe ratio",
            domain=SHARPE_DOMAIN,
        )
        with cell:
            read = "Dot: the ratio of the run. Line: its 95% interval. Both charts have the same scale."
            parts.figure(fig, f"sharpe_{period}", PERIOD_NAMES[period], read)


def _board(board, columns: dict, key: str) -> None:
    formats = {c: fmt for c, (fmt, _, _) in columns.items() if fmt}
    names = {c: (title, meaning or None) for c, (_, title, meaning) in columns.items()}
    parts.table(board[list(columns)], key, formats, names)


def _tiles(c: parts.Choice) -> None:
    facts = c.facts
    every = saved.scoreboard(c.results, c.period, METHODS)
    above = int((every.excess > 0).sum())
    cells = st.columns(4)
    cells[0].metric("Treasury bills, per year", f"{facts['cash_annual_return']:.1%}", border=True)
    cells[1].metric("Methods that earned more", f"{above} of {len(METHODS)}", border=True)
    cells[2].metric("Complete weeks", facts["complete_weeks"], border=True)
    cells[3].metric(
        "Stress weeks",
        facts["stress_decisions"],
        border=True,
        help="Weeks decided with the VIX, an index of expected stock-market volatility, at 25 or more.",
    )


def _verdict(results) -> str:
    """What the 14 intervals say, written from the data."""
    away = saved.ratios_away_from_zero(results)
    total = len(results.table("sharpe"))
    above = [r for r in away if r[2] > 0]
    below = [r for r in away if r[3] < 0]
    weeks = saved.period_facts(results, "validation")["complete_weeks"]
    lines = [
        f"One history of seven years says little: the standard error of a Sharpe ratio is about "
        f"{stat.rule_of_thumb_se(weeks):.2f}, so a method needs a true ratio near "
        f"{stat.smallest_detectable_sharpe(weeks):.1f} before such data tell it from zero in four cases "
        "out of five."
    ]
    if above:
        lines.append(f"{len(above)} of the {total} intervals lie above zero: {_list(above)}.")
    else:
        lines.append(
            f"None of the {total} intervals lies above zero: no method is shown to earn more than "
            "Treasury bills."
        )
    if below:
        verb = "lies" if len(below) == 1 else "lie"
        count = "One" if len(below) == 1 else str(len(below))
        lines.append(f"{count} {verb} below zero: {_list(below)}.")
    return " ".join(lines)


def _list(rows) -> str:
    return "; ".join(f"{m} in the {period} period ({_interval(low, high)})" for m, period, low, high in rows)


def _interval(low: float, high: float) -> str:
    return f"{low:.2f} to {high:.2f}".replace("-", "−")  # a real minus sign
