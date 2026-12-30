"""Texts of the lab: what each control changes, what each view shows, and the ready-made examples."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

EXPLORATION = "Validation period: exploration, in-sample"

QUESTION = """
*Which book would each method choose this week, with your settings?* Choose a week, the methods and what
you want to change, then press **Solve**. The models of the study solve the week where you are: the same
code, with your numbers in it.
"""
CAREFUL = """
These weeks belong to the years on which the settings of the study were chosen. A setting that looks good
here has been found by looking: it says how a model reacts, not what it will earn.
"""

# setting -> (name, what it changes). The names are those of the controls and of the line above the answer.
CONTROLS: Mapping[str, tuple[str, str]] = MappingProxyType(
    {
        "theta": (
            "Forecast scale ϑ",
            "How much of the forecast is believed. 1 takes the signals at their word, the study halves them. "
            "B1 uses no forecast.",
        ),
        "sleeve_weights": (
            "Weight of each sleeve in the forecast",
            "1 is the study. 0 switches a sleeve off, 2 doubles its part of the forecast.",
        ),
        "lam": (
            "Price of large losses λ",
            "For SP-CVaR and SP-MS: weight of the CVaR of the loss in the objective. With 0, SP-CVaR is SP.",
        ),
        "beta": (
            "CVaR level β, %",
            "For SP-CVaR and SP-MS: 95% looks at the mean of the 5% largest losses.",
        ),
        "lam_mv": (
            "Risk aversion λ_mv",
            "For B3: price of the variance. A larger one gives a smaller book.",
        ),
        "eps": (
            "Accepted chance of a broken limit ε, %",
            "For CC: share of the scenarios of next week in which a limit may break.",
        ),
        "cc_form": (
            "Form of CC",
            "A counts the scenarios that break a limit, with an integer program: exact, and slow in a "
            "browser. B replaces the count by a stricter condition that is a linear program: immediate.",
        ),
        "n": (
            "Scenarios",
            "For B2, SP, SP-CVaR and SP-MS, and to judge every book. These are the draws of the study.",
        ),
        "n_chance": ("Scenarios of CC", "CC needs more of them: 1% of 100 scenarios would be a single one."),
        "H": ("Weeks of the tree", "For SP-MS: how many weeks its plan covers."),
        "tree_no": ("Tree number", "For SP-MS: another random tree of the same week. The study used 1."),
        "lam_ms": ("Price of large losses in the tree", "For SP-MS: weight of CVaR in the multiweek plan."),
        "cap_from_tree": (
            "The tree limits the leverage",
            "For SP-MS: on, the plan gives sleeve weights and a leverage limit. Off, weights only.",
        ),
        "leverage": ("Leverage limit", "The largest risk-weighted leverage of the fund. The study allows 4."),
        "trade_share": (
            "Largest trade, % of daily volume",
            "Largest trade in one instrument, as a share of what the market trades in a day.",
        ),
        "cost_multiplier": (
            "Trading costs ×",
            "Multiplies spread, fees, market impact and the short-sale fee. Costs can never be switched off.",
        ),
    }
)
WEEK = "One of the 24 weeks of the report's experiments: 12 calm ones, and the 12 with the highest VIX."
START = (
    "What the fund holds before the decision: the book that this method held that week in the study, or "
    "nothing. From cash, SP-CVaR opens no position in any of the 24 weeks."
)
SIZE = (
    "A larger fund moves the market more and reaches the volume limits earlier. *As in the study*: \\$100M "
    "from cash, and with the study's own book the value the fund had reached that week."
)
METHODS = "Each method solves the same week. CC with Form A is slow in a browser, the others are immediate."

TREE_COSTS = (
    "Today's trades pay the costs that you chose. The tree itself counts on the costs of the study's "
    "\\$100M fund, unless the market data are on this machine."
)

VIEWS: Mapping[str, str] = MappingProxyType(
    {
        "Books": "The positions that each method would hold, side by side.",
        "Limits": "How much of each risk limit every book uses.",
        "Trades": "How one method gets from the starting book to the new one, and what it pays.",
        "Scenarios": "What next week would do to each book, scenario by scenario.",
        "Model": "Why one method chose its book: its objective in parts, and what its solver reports.",
        "Value of information": "What planning for many scenarios is worth this week, and what knowing "
        "next week would be worth.",
    }
)


@dataclass(frozen=True)
class Example:
    """A question with its settings: one click fills the form and solves it."""

    name: str
    look: str  # what to look at
    methods: tuple[str, ...]
    settings: Mapping[str, object] = field(default_factory=dict)
    size: str | None = None
    start: str | None = None
    view: str = "Books"


EXAMPLES = (
    Example(
        "As in the study",
        "The frozen settings, from the book that each method held that week.",
        ("B2", "B3", "SP-CVaR"),
    ),
    Example(
        "A $5bn fund",
        "Fifty times the money: compare the trades with what the market can absorb.",
        ("B2", "B3", "SP"),
        size="$5bn",
        view="Trades",
    ),
    Example(
        "Large losses cost nothing",
        "From cash, without a price on CVaR: SP-CVaR is SP, and opens the book that it refused in the study.",
        ("SP", "SP-CVaR", "SP-MS"),
        {"lam": 0.0, "lam_ms": 0.0},
        start="cash",
    ),
    Example(
        "Costs three times higher",
        "Over the 24 weeks these methods then trade about a third as much. On 26 August 2015 B2 is an "
        "exception: it starts above a limit, and must trade at any cost.",
        ("B2", "B3", "SP-CVaR"),
        {"cost_multiplier": 3.0},
        view="Trades",
    ),
)

VARIANTS = """
*What would the study have found with other settings?* To choose three of them, it ran 18 backtests over
the seven validation years. They are saved, so nothing is computed here.
"""
VARIANTS_CAREFUL = """
The study chose its settings from these runs. The highest of several results is partly luck, which is why
the test years were kept apart until every choice was frozen.
"""
VARIANT_TEXTS: Mapping[str, str] = MappingProxyType(
    {
        "λ of SP-CVaR": (
            "The price of large losses in the two-stage model. A higher price makes smaller books, until "
            "there is none: from λ = 0.1 the fund stays in cash for seven years."
        ),
        "λ without forced trades": (
            "The same model when it does not plan the trades that a broken limit would force. The model "
            "that plans them counts on them: at each λ below 0.1 it starts more weeks above a limit than "
            "the one here. These runs are a comparison, and no method of the study uses them."
        ),
        "λ_mv of B3": (
            "The price of the variance in the mean–variance model. A higher price gives a smaller book and "
            "less risk. The study's choice is the lowest price of the list, so a longer list could have "
            "given another one."
        ),
        "ε of CC": (
            "The accepted chance that a limit breaks next week. A higher one gives a larger book, and more "
            "weeks that start above a limit."
        ),
    }
)
