"""The method card: the same twelve parts, in the same order, for each of the seven methods (memo 18 §3).

Texts are Markdown. ``«name»`` stands for a number: a result or a frozen setting that the page reads
from the results bundle (``services/cards.py``). ``[@Key]`` stands for a reference of the report.
"""

from __future__ import annotations

from dataclasses import dataclass, fields


@dataclass(frozen=True)
class Stages:
    """Who knows what, and when. The first thing to ask of a stochastic program."""

    known_today: str
    decided_today: str
    seen_later: str
    decided_later: str


@dataclass(frozen=True)
class Reading:
    """A piece of mathematics and what it says."""

    tex: str  # empty when the words are enough
    says: str


@dataclass(frozen=True)
class Objective:
    label: str  # of the equation in reports/main.tex
    lines: tuple[str, ...]
    terms: tuple[Reading, ...]
    before: str = ""  # what to know before reading the formula


@dataclass(frozen=True)
class Solved:
    kind: str  # class of problem
    solver: str
    point: str  # the algorithmic point that matters
    variables: int | None = None  # at the frozen settings; a test builds the model and counts
    constraints: int | None = None
    integers: int = 0


@dataclass(frozen=True)
class Setting:
    name: str
    tried: str
    chosen: str
    why: str


@dataclass(frozen=True)
class Twin:
    method: str
    measures: str  # what the comparison with it measures


@dataclass(frozen=True)
class Judged:
    strengths: tuple[str, ...]
    weaknesses: tuple[str, ...]
    twins: tuple[Twin, ...]


@dataclass(frozen=True)
class Code:
    what: str
    path: str  # from the root of the repository
    name: str  # function or class defined in that file


@dataclass(frozen=True)
class Theory:
    text: str
    code: tuple[Code, ...]


@dataclass(frozen=True)
class Card:
    """The fields are the twelve parts, in the order in which the page shows them."""

    sentence: str
    stages: Stages
    symbols: tuple[tuple[str, str, str], ...]  # symbol, meaning, unit
    objective: Objective
    constraints: tuple[Reading, ...]
    scenarios: str
    solved: Solved
    settings: tuple[Setting, ...]
    decision: str  # what to look at in the saved decision
    found: str
    judged: Judged
    theory: Theory


TITLES = {
    "sentence": "In one sentence",
    "stages": "Stages and information",
    "symbols": "Symbols",
    "objective": "Objective",
    "constraints": "Constraints",
    "scenarios": "Scenarios",
    "solved": "How it is solved",
    "settings": "Settings",
    "decision": "A real decision",
    "found": "What the study found",
    "judged": "Strengths, weaknesses and twin",
    "theory": "Theory and code",
}
PARTS = tuple(f.name for f in fields(Card))
