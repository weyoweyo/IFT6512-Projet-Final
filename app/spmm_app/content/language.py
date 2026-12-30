"""The two languages of the app.

A text is written in English where it is used, and the English text is its key in the catalogue of
the Chinese ones (``content/zh``), as with gettext: ``t("Show the table")``. Technical terms, tickers,
formulas and references stay in English in a Chinese text. Nothing is translated while the app runs.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from datetime import date
from functools import cache

EN, ZH = "en", "zh"
LANGUAGES = {EN: "English", ZH: "中文"}
CHINESE = re.compile(r"[\u4e00-\u9fff]")
ENGLISH = re.compile(r"[a-z]{3,}")  # a word, and not a code such as SP-CVaR or XLK
GAP = re.compile(
    r"(?<=[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]) (?=[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef])"
)

_source: list[Callable[[], str]] = [lambda: EN]
untranslated: set[str] = set()  # texts asked for in Chinese that have none; a test wants it empty


def ask(source: Callable[[], str]) -> None:
    """Where the language of the reader is found. The pages set it: each visitor has one."""
    _source[0] = source


def current() -> str:
    return _source[0]()


def t(text: str, /, **values: object) -> str:
    """The text in the language of the reader, with each ``{name}`` replaced by its value.

    Without values the text is taken as it is, so the braces of a formula need no care. A text that is
    already Chinese comes back unchanged. A value named ``en_...`` is English grammar ("have", "has"),
    which only the English text uses.
    """
    if current() == EN:
        return text.format(**values) if values else text
    found = _chinese().get(text)
    if found is None:
        found = text
        if ENGLISH.search(text) and not CHINESE.search(text):
            untranslated.add(text)
    if not values:
        return found
    words = {k: v for k, v in values.items() if isinstance(v, str) and not k.startswith("en_")}
    return tidy(found.format(**values | {k: _word(v) for k, v in words.items()}))


def tidy(text: str) -> str:
    """Chinese has no space between its words: the one that a sentence keeps beside a number goes when a
    Chinese word stands there instead. An English text is not touched."""
    return GAP.sub("", text)


def known(word: str) -> str:
    """A word that comes with the data: in the language of the reader if the catalogue has it."""
    return word if current() == EN else _word(word)


def option(word: str) -> str:
    """A word of an address, as a control of this language shows it. A link can come from the other one."""
    if current() == EN:
        if not CHINESE.search(word):
            return word
        english = _english()
        return english.get(word) or " ".join(english.get(part, part) for part in word.split(" "))
    return _word(word)


def day(when: date) -> str:
    """26 August 2015, 2015 年 8 月 26 日"""
    if current() == EN:
        return f"{when.day} {when:%B %Y}"
    return f"{when.year} 年 {when.month} 月 {when.day} 日"


def listed(names: Iterable[str], last: str = ", ") -> str:
    """Names in a row; ``last`` stands before the last one in English."""
    names = [known(n) for n in names]
    if current() != EN:
        return "、".join(names)
    return last.join([", ".join(names[:-1]), names[-1]]) if len(names) > 1 else "".join(names)


def clauses(texts: Iterable[str]) -> str:
    """Parts of a sentence in a row."""
    return ("; " if current() == EN else "；").join(texts)


def _chinese() -> dict[str, str]:
    from . import zh  # only for a reader of Chinese

    return zh.TEXTS


@cache
def _english() -> dict[str, str]:
    from . import zh

    return {chinese: english for english, chinese in zh.TEXTS.items() if english in zh.OPTIONS}


@cache
def _word(word: str) -> str:
    from . import zh

    found = zh.TEXTS.get(word)
    if found is not None:
        return found
    for pattern, chinese in zh.PATTERNS:
        match = pattern.fullmatch(word)
        if match:
            return tidy(chinese(*(_word(part) for part in match.groups(""))))
    return word
