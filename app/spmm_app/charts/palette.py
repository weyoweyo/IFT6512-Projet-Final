"""Colours. One per method, in a fixed order that no filter changes; the report uses the same.

Both sets pass ``validate_palette.js`` of the dataviz skill (output in ``progress.md`` §6). On the
light surface four of the seven are below a contrast of 3, so every chart has a table under it.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass

from ..content.methods import METHODS

CASH = "cash"
SERIES = (*METHODS, CASH)  # the domain of every colour scale by method


@dataclass(frozen=True)
class Palette:
    methods: tuple[str, ...]
    cash: str
    muted: str  # a method that is drawn but not highlighted
    ink: str
    second_ink: str  # reference lines and their names
    surface: str
    shade: str  # stress weeks
    gain: str
    loss: str
    total: str
    middle: str  # neutral middle of the diverging scale
    ramp: tuple[str, str]  # one hue, from "near zero" to "large"
    steps: tuple[str, ...]  # one hue in five steps, for a series of ordered settings


LIGHT = Palette(
    methods=("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"),
    cash="#666666",
    muted="#cfcfcf",
    ink="#191919",
    second_ink="#666666",
    surface="#ffffff",
    shade="#191919",
    gain="#257de0",
    loss="#dc3c3d",
    total="#8a8a8a",
    middle="#efefef",
    ramp=("#e9f3fe", "#1757ac"),
    steps=("#84b9f3", "#519ced", "#2370cd", "#1757ac", "#0e3d7e"),
)
DARK = Palette(
    methods=("#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef"),
    cash="#a8a8a8",
    muted="#4a4a4a",
    ink="#efefef",
    second_ink="#9c9c9c",
    surface="#191919",
    shade="#efefef",
    gain="#338ced",
    loss="#dc3c3d",
    total="#8a8a8a",
    middle="#383838",
    ramp=("#22303f", "#6aabf1"),
    steps=("#1b64be", "#338ced", "#6aabf1", "#9dc8f7", "#cce3fd"),
)

# How a run of an algorithm ended. Never colour alone: each has a sign and a name.
STATUS = {
    "good": "#0aac23",
    "warning": "#fbb315",
    "serious": "#f18a59",
    "critical": "#dc3c3d",
}


def _rgb(colour: str) -> tuple[int, int, int]:
    return tuple(int(colour[i : i + 2], 16) for i in (1, 3, 5))


def blend(value: float, stops: Sequence[float], colours: Sequence[str]) -> str:
    """The colour that a linear scale (``interpolate="rgb"``) gives to a value."""
    value = min(max(value, stops[0]), stops[-1])
    k = next(i for i in range(1, len(stops)) if value <= stops[i])
    share = (value - stops[k - 1]) / (stops[k] - stops[k - 1])
    ends = zip(_rgb(colours[k - 1]), _rgb(colours[k]), strict=True)
    return "#" + "".join(f"{round(a + share * (b - a)):02x}" for a, b in ends)


def contrast(first: str, second: str) -> float:
    """Contrast ratio of two colours (WCAG 2): 1 when equal, 21 for black on white."""

    def luminance(colour: str) -> float:
        parts = [c / 255 for c in _rgb(colour)]
        linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    low, high = sorted((luminance(first), luminance(second)))
    return (high + 0.05) / (low + 0.05)


def readable_on(background: str) -> str:
    """The dark or the light text colour, whichever reads better on ``background``."""
    return max((LIGHT.ink, "#ffffff"), key=lambda ink: contrast(ink, background))


def palette(dark: bool) -> Palette:
    return DARK if dark else LIGHT


def series_colours(p: Palette, highlight: Collection[str] = ()) -> list[str]:
    """One colour per name of ``SERIES``: its own, or grey when others are highlighted."""
    own = dict(zip(METHODS, p.methods, strict=True))
    shown = [own[m] if not highlight or m in highlight else p.muted for m in METHODS]
    return [*shown, p.cash]


def slots(p: Palette, n: int) -> list[str]:
    """Colours of ``n`` series that are not methods: the start of the same tested order."""
    if n > len(p.methods):
        raise ValueError(f"{n} series are too many for one chart")
    return list(p.methods[:n])


def tint(colour: str, p: Palette, share: float = 0.28) -> str:
    """A pale version of a colour, on which the text colour of the page can be read."""
    return blend(share, (0.0, 1.0), (p.surface, colour))
