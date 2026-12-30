"""Numbers written as text, and texts with numbers left open."""

from __future__ import annotations

import re
from collections.abc import Mapping

from ..content.language import known, tidy
from ..ports import PortError

OPEN = re.compile(r"«([^»]*)»")
DISPLAY = re.compile(r"\$\$(.+?)\$\$", re.DOTALL)


def minus(text: str) -> str:
    """Hyphens in front of a digit become real minus signs."""
    return re.sub(r"(?<![\w-])-(?=\d)", "−", text)


def percent(x: float, digits: int = 1, *, sign: bool = False) -> str:
    """0.0312 -> 3.1%"""
    return number(100 * x, digits, sign=sign) + "%"


def number(x: float, digits: int = 0, *, sign: bool = False) -> str:
    text = f"{x:{'+' if sign else ''},.{digits}f}"
    if float(text.replace(",", "")) == 0:
        text = text.lstrip("-+")  # never "−0.0"
    return minus(text)


def plain(x: float) -> str:
    """As few digits as the number needs: 0.05, 2, 1,372."""
    return minus(f"{x:,.10g}")


def displayed(text: str) -> str:
    """Formulas between ``$$`` on lines of their own: Markdown then centres them."""
    return DISPLAY.sub(lambda m: f"$$\n{m[1].strip()}\n$$", text)


def fill(text: str, facts: Mapping[str, str]) -> str:
    """Replace each «name» by its value; a name without a value is an error, never an empty place."""

    def of(match: re.Match) -> str:
        if match[1] not in facts:
            raise PortError(f"a text of the app asks for the unknown number {match[1]!r}")
        return known(facts[match[1]])  # a number, or a word such as a month

    return tidy(OPEN.sub(of, text))
