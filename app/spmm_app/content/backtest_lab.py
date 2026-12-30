"""Texts of the backtest lab."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

QUESTION = """
*What would the study have found with your settings?* Choose the weeks, the methods and what you want to
change, then press **Run**. The fund starts in cash, decides every week with the data of that day, trades
one day later and pays all its costs. Each method also runs with the settings of the study, on the same
weeks, so that you always compare two backtests and never judge one alone.
"""
CAREFUL = """
Only the validation years are here, 2013 to 2019: the settings of the study were chosen on them, and yours
will be too. The more settings you try, the higher the highest result becomes by luck, so the page counts
them. The test years cannot be asked for.
"""
NO_HISTORY = """
**A backtest needs the daily market history, which this site does not carry:** the data come from Yahoo
Finance, whose terms do not allow publishing them. There are two ways to use this page.
"""
NO_HISTORY_HERE = """
**A backtest needs the daily market history, and it is not on this machine:** the data come from Yahoo
Finance, whose terms do not allow publishing them. There are two ways to use this page.
"""
LOCALLY = """
**On your machine.** Follow the README of the project: download the data, prepare them, then start the app.
"""
COMMAND = "uv run --with-requirements app/requirements.txt streamlit run app/streamlit_app.py"
OWN_FILE = """
**Here, with your own file.** If you have prepared the data on your machine, choose
`data/processed/panel.parquet` below.
"""
STAYS_IN_BROWSER = "The app runs inside your browser: the file is read there and is sent nowhere."
STAYS_ON_SERVER = "The file is kept in the memory of this session only."
MEANWHILE = "Without data, *Saved variants* shows the backtests that the study ran with other settings."

WINDOW = (
    "First and last month, both included. The fund starts in cash in the first week, so a window that "
    "starts later is not a part of the study's own run."
)
SIZE = "The study starts with \\$100M. A larger fund moves the market more."
METHODS = (
    "Each method runs twice, unless you change nothing that it reads. CC with Form A solves an integer "
    "program every week: about one second each on a laptop."
)
FORM_B = (
    "In a browser, CC runs with Form B, for your settings and for the reference: Form A would take minutes "
    "for a few weeks."
)
HOW_TO_READ = (
    "The p-value: how often two settings of equal skill would differ by at least so much. It judges this "
    "comparison alone: after 20 settings, one p-value below 0.05 is expected without any difference in "
    "skill. The deflated Sharpe ratio is 1 minus the p-value of the ratio after counting every setting that "
    "was tried; below 0.95, luck is not excluded."
)
LEDGER = (
    "Every backtest of this session: one line before its first week, one at its end. Runs that were "
    "cancelled or failed keep theirs. Choosing the weeks is choosing too: if you looked at several windows, "
    "the one you like most owes something to luck, even with the settings of the study. The ledger lives in "
    "this session only; the project's own log is not touched."
)
HYPOTHETICAL = (
    "Hypothetical results. Costs, margins and fees are assumed constants, and nobody traded these books."
)

LOOKS: Mapping[str, tuple[str, str, str]] = MappingProxyType(  # name -> (column, axis, how to read it)
    {
        "Wealth": (
            "wealth",
            "value of one dollar",
            "One dollar on the first day of trading, after all costs.",
        ),
        "Drawdown": (
            "drawdown",
            "below the last peak",
            "How far the value is below its highest past level, at the end of each week.",
        ),
        "Leverage": (
            "leverage",
            "leverage",
            "Risk-weighted leverage of the book after the trades of the week.",
        ),
    }
)


@dataclass(frozen=True)
class Example:
    """A question with its settings: one click fills the form and runs it."""

    name: str
    look: str
    methods: tuple[str, ...]
    months: tuple[str, str]
    settings: Mapping[str, object] = field(default_factory=dict)


EXAMPLES = (
    Example(
        "Repeat the study",
        "The frozen settings over the seven years: the saved run of the study must come out again.",
        ("B2", "SP"),
        ("2013-01", "2019-12"),
    ),
    Example(
        "A lower price of large losses",
        "SP-CVaR with λ = 0.02 instead of 0.05. The study ran this one too: compare with Saved variants.",
        ("SP-CVaR",),
        ("2013-01", "2019-12"),
        {"lam": 0.02},
    ),
    Example(
        "Costs doubled, 2015 and 2016",
        "Do the methods trade less when trading costs twice as much, and does it save them?",
        ("B2", "B3", "SP"),
        ("2015-01", "2016-12"),
        {"cost_multiplier": 2.0},
    ),
)
