"""The two languages: every text has its Chinese, both say the same numbers, and a switch loses nothing."""

from __future__ import annotations

import ast
import re
import subprocess
import sys
import unicodedata
from collections import Counter
from collections.abc import Iterator
from functools import cache
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
import test_app_pages as app
from streamlit.testing.v1 import AppTest

from spmm_app.content import language, zh
from spmm_app.content.language import CHINESE, EN, ENGLISH, ZH
from spmm_app.views import pages, show

APP = Path(__file__).resolve().parents[1]
SOURCES = sorted(p for p in (APP / "spmm_app").rglob("*.py") if "zh" not in p.parts)
TEXTS = [pytest.param(k, v, id=" ".join(k.split())[:50]) for k, v in zh.TEXTS.items()]
STAYS = r"\$\$.*?\$\$|(?<!\\)\$(?:[^$\n\\]|\\.)*\$|```.*?```|`[^`]*`|«[^»]*»|\[?@\w+[^\]\s]*\]?|\{[^{}]*\}"
CALLS = ("t", "known", "listed", "day", "clauses", "option")


@pytest.fixture
def chinese() -> Iterator[None]:
    asked = language._source[0]
    language.ask(lambda: ZH)
    yield
    language.ask(asked)


def marks(text: str) -> dict[str, object]:
    """What a translation must leave as it is."""
    bare = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    return {
        "numbers": Counter(re.findall(r"«[^»]*»", text)),
        "references": sorted(re.findall(r"@[A-Z]\w+\d{4}", text)),
        "formulas": sorted(re.findall(r"\$\$.*?\$\$|(?<!\\)\$(?:[^$\n\\]|\\.)*\$", text, re.DOTALL)),
        "code": sorted(re.findall(r"```.*?```", text, re.DOTALL) + re.findall(r"`[^`\n]+`", bare)),
        "links": sorted(re.findall(r"\]\(([^)]*)\)", text)),
        "icons": sorted(re.findall(r":material/\w+:", text)),
    }


def names(text: str) -> set[str]:
    without = re.sub(r"\$\$.*?\$\$|(?<!\\)\$(?:[^$\n\\]|\\.)*\$", "", text, flags=re.DOTALL)
    return set() if "\\" in without.replace("\\$", "").replace("\\{", "{") else set(NAME.findall(without))


NAME = re.compile(r"\{(\w+(?::[^{}]*)?)\}")


# ------------------------------------------------------------------------------ the catalogue
@pytest.mark.parametrize(("english", "chinese_text"), TEXTS)
def test_a_translation_keeps_the_marks_of_its_text(english: str, chinese_text: str) -> None:
    assert marks(chinese_text) == marks(english)
    said, kept = names(english), names(chinese_text)
    grammar = {n for n in said if n.startswith("en_")}
    assert said - grammar <= kept
    assert kept <= said or grammar  # a value that only the Chinese uses stands for the grammar


def test_a_planted_fault_of_a_translation_is_caught() -> None:
    text = "In «weeks» weeks {method} lost $x$ [@Mak1999], see `run`."
    assert marks(text) == marks("{method} 在 «weeks» 周里亏了 $x$ [@Mak1999]，见 `run`。")
    for wrong in ("«week»", "$y$", "[@Mak1998]", "`runs`"):
        old = {"«week»": "«weeks»", "$y$": "$x$", "[@Mak1998]": "[@Mak1999]", "`runs`": "`run`"}[wrong]
        assert marks(text.replace(old, wrong)) != marks(text)
    assert names("{a} {b:.0%} $\\{c\\}$ \\{size}") == {"a", "b:.0%", "size"}


def test_no_text_stands_in_two_modules() -> None:
    assert sum(len(part.TEXTS) for part in zh.PARTS) == len(zh.TEXTS)


@pytest.mark.parametrize(("english", "chinese_text"), TEXTS)
def test_a_translation_is_written_as_chinese(english: str, chinese_text: str) -> None:
    bare = re.sub(STAYS, "x", chinese_text, flags=re.DOTALL)
    assert not re.search(r"[\u4e00-\u9fff][,;:!?]", bare), "a half-width mark after a Chinese word"
    assert not re.search(r"[\u4e00-\u9fff，。；：] [\u4e00-\u9fff，。；：]", bare), "a space between words"
    assert not re.search(r"。。|，，|，。|。，|：。", bare)
    assert unclosed(chinese_text) == []


def unclosed(text: str) -> list[str]:
    """Stars that Markdown leaves on the screen. Next to a letter, a star does not open before a mark and
    does not close after one (CommonMark, rule of the flanking runs), and a Chinese character is a letter.
    A space outside the stars repairs it. A formula begins and ends with a mark, the dollar."""
    bare = re.sub(r"```.*?```|\$\$.*?\$\$", "\n", text, flags=re.DOTALL)
    bare = re.sub(r"`[^`\n]*`|\\[*$]", ".", re.sub(r"(?<!\\)\$(?:[^$\n\\]|\\.)*\$", "$x$", bare))
    left: list[str] = []
    for line in re.sub(r"(?m)^\s*[*-] ", "", bare).split("\n"):
        opened: list[str] = []
        for run in re.finditer(r"\*+", line):
            before, after = f" {line}"[run.start()], f"{line} "[run.end()]
            opens = not after.isspace() and (_letter(after) or not _letter(before))
            closes = not before.isspace() and (_letter(before) or not _letter(after))
            if closes and opened and opened[-1] == run.group():
                opened.pop()
            elif opens:
                opened.append(run.group())
            else:
                left.append(line[max(0, run.start() - 12) : run.end() + 6])
        left += [line] if opened else []
    return left


def _letter(sign: str) -> bool:
    return not sign.isspace() and unicodedata.category(sign)[0] not in "PS"


def test_a_bold_word_that_markdown_would_not_close_is_caught() -> None:
    for broken in ("**结论。**模型", "采用**“现金”**", "**$N$**个情景", "取**$x$** 为零", "**结论"):
        assert unclosed(broken), broken
    for whole in (
        "**结论。** 模型，见*方法*页面，**不**稳定",
        "（**extensive form**）；再加惩罚（**progressive hedging**，PH）",
        "- **情景数，$N$**。试过：100。采用：**100，mean-matched**。\n- $a*b$ 和 `c*d`",
        "采用 **“现金”** 和 **$N$** 个情景",
    ):
        assert unclosed(whole) == [], whole


FORBIDDEN = (
    r"保证(?!金)|必然|稳赚|推荐买|推荐投资|最优策略|最佳|最优参数|打败|击败|战胜|样本外"
    r"|最坏情况|获利机会"
)


def test_the_chinese_promises_nothing() -> None:
    assert [v for v in zh.TEXTS.values() if re.search(FORBIDDEN, v)] == []


# ------------------------------------------------------------------------------ the source
@cache
def trees() -> dict[Path, ast.Module]:
    return {p: ast.parse(p.read_text(encoding="utf-8")) for p in SOURCES}


def folded(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = folded(node.left), folded(node.right)
        return a + b if a is not None and b is not None else None
    return None


def calls(tree: ast.AST) -> Iterator[ast.Call]:
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in CALLS:
            yield node


def test_every_text_that_the_source_asks_for_has_its_chinese() -> None:
    """Also those of rare cases, which no tour of the app can reach."""
    missing = [
        (path.name, node.lineno, text)
        for path, tree in trees().items()
        for node in calls(tree)
        if node.func.id == "t"
        for part in ast.walk(node.args[0])
        if (text := folded(part)) and ENGLISH.search(re.sub(STAYS, "", text)) and text not in zh.TEXTS
    ]
    assert missing == []


# Put together from two constants, or words of the results bundle.
FROM_ELSEWHERE = {
    "sectors",
    "countries",
    "commodities",
    "index futures",
    "treasury futures",
    "equity",
    "Treasury futures",
    "ETF",
    "future",
    "Year",
    "Stages",
}
JOINED = (" Here the spread of", "Price gains before costs", "Share of the weeks with a leverage below 0.1")


def test_no_translation_is_left_from_a_text_that_changed() -> None:
    said = {text for tree in trees().values() for node in ast.walk(tree) if (text := folded(node))}
    left = [k for k in zh.TEXTS if k not in said and k not in FROM_ELSEWHERE]
    assert [k for k in left if not any(part in k for part in JOINED)] == []


def test_nothing_is_translated_when_a_module_is_loaded() -> None:
    """At that moment no visitor is there, and the text would keep one language for everybody."""
    early = []
    for path, tree in trees().items():
        inside = {
            id(n)
            for f in ast.walk(tree)
            if isinstance(f, ast.FunctionDef | ast.Lambda)
            for body in (f.body if isinstance(f.body, list) else [f.body])
            for n in ast.walk(body)
        }
        early += [(path.name, c.lineno) for c in calls(tree) if id(c) not in inside]
    assert early == []


def test_a_reader_of_english_does_not_load_the_chinese_texts() -> None:
    code = (
        "import sys; sys.path[:0] = ['app', 'app/tools', 'app/tests']; import test_app_pages as app; "
        "at = app.open_app('methods'); assert not at.exception; "
        "print([m for m in sys.modules if m.startswith('spmm_app.content.zh')])"
    )
    done = subprocess.run([sys.executable, "-c", code], cwd=APP.parent, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-2000:]
    assert done.stdout.strip().splitlines()[-1] == "[]"


# ------------------------------------------------------------------------------ words and numbers
@pytest.mark.parametrize(
    ("english", "said"),
    [
        ("2015-08-26 stress", "2015-08-26 压力"),
        ("2015-08-26, calm", "2015-08-26 平静"),
        ("✗ 2.0 min", "✗ 2.0 分钟"),
        ("✓ at the optimum", "✓ 到达最优解"),
        ("less than 0.01 s", "不到 0.01 秒"),
        ("$5 billion", "50 亿美元"),
        ("$2.5 billion", "25 亿美元"),
        ("$100 million", "1 亿美元"),
        ("$50 million", "5000 万美元"),
        ("4 times the NAV", "NAV 的 4 倍"),
        ("net KRW, short", "KRW 净空头"),
        ("net equity, long", "股票净多头"),
        ("28 December 2023", "2023 年 12 月 28 日"),
        ("Mar 2020 to Apr 2020", "2020 年 3 月至 2020 年 4 月"),
        ("1%, 5%, 10%", "1%、5%、10%"),
        ("0.15, 0.3, ∞; 504, 1,260, ∞", "0.15、0.3、∞；504、1,260、∞"),
        ("6d778f0 with uncommitted changes (site build)", "6d778f0，有未提交的修改（网站版本）"),
        (
            "minimize x subject to x ≥ 1, x ≤ 2: value 1.00, expected 1, at (1.0, 0.5); 4.0 ms",
            "最小化 x，约束 x ≥ 1, x ≤ 2：得到 1.00，应为 1，解为 (1.0, 0.5)；4.0 ms",
        ),
        ("λ = 0.05 (chosen)", "λ = 0.05（选定）"),
        ("A, integer program", "A，整数规划"),
        ("SP-CVaR", "SP-CVaR"),
        ("2015-08-26", "2015-08-26"),
        ("1,372", "1,372"),
    ],
)
def test_words_that_come_with_the_data(chinese: None, english: str, said: str) -> None:
    assert language.known(english) == said


def test_a_day_in_both_languages(chinese: None) -> None:
    when = pd.Timestamp("2015-08-26")
    assert language.day(when) == "2015 年 8 月 26 日"
    assert language.listed(["B1", "cash"], " and ") == "B1、现金"
    language.ask(lambda: EN)
    assert language.day(when) == "26 August 2015"
    assert language.listed(["B1", "B2", "cash"], " and ") == "B1, B2 and cash"


def test_a_space_goes_where_a_chinese_word_takes_the_place_of_a_number(chinese: None) -> None:
    assert language.tidy("中位数是 不到 1 bp，从 现金 出发。 然后") == "中位数是不到 1 bp，从现金出发。然后"
    assert language.tidy("no space of an English text is touched") == "no space of an English text is touched"


def test_a_word_of_an_address_leads_back_to_one_english_word() -> None:
    assert zh.OPTIONS <= set(zh.TEXTS)
    assert len({zh.TEXTS[o] for o in zh.OPTIONS}) == len(zh.OPTIONS)
    for word in zh.OPTIONS | {"2015-08-26 stress", "2013-07-03 calm", "$5bn", "SP-MS"}:
        asked = language._source[0]
        try:
            language.ask(lambda: ZH)
            shown = language.known(word)
            assert language.option(word) == language.option(shown) == shown
            language.ask(lambda: EN)
            assert language.option(shown) == language.option(word) == word
        finally:
            language.ask(asked)


# ------------------------------------------------------------------------------ the switch
def switch(at: AppTest, to: str) -> AppTest:
    return next(c for c in at.button_group if c.key == "language").set_value(to).run()


def value(at: AppTest, key: str) -> object:
    return at.session_state[key]


def test_the_switch_translates_the_page_and_keeps_the_choices() -> None:
    at = app.open_app("performance", period="Test", method="SP-MS")
    assert app.titles(at) == ["Performance"]
    at = switch(at, ZH)
    assert not at.exception, [e.value for e in at.exception]
    assert app.titles(at) == ["业绩"]
    assert (value(at, "period"), value(at, "method")) == ("Test", "SP-MS")
    assert at.query_params["lang"] == ZH
    at = switch(at, EN)
    assert app.titles(at) == ["Performance"]
    assert (value(at, "period"), value(at, "method")) == ("Test", "SP-MS")
    assert "lang" not in at.query_params


def test_only_a_change_of_language_or_page_writes_in_the_address(monkeypatch: pytest.MonkeyPatch) -> None:
    """In a run that redraws the page Streamlit does not know what the browser has just written there:
    a word written at each run wiped the choice of the visitor (seen in WebKit)."""
    written, address = [], type(st.query_params)
    write = address.__setitem__

    def noted(self, name: str, value: str) -> None:
        written.append(name)
        write(self, name, value)

    monkeypatch.setattr(address, "__setitem__", noted)
    at = app.open_app("performance")
    at = switch(at, ZH)
    assert written == ["lang"]
    at = next(c for c in at.button_group if c.key == "period").set_value("测试期").run()
    assert written == ["lang"] and value(at, "period") == "Test"


def test_every_control_of_the_address_is_known_to_the_switch() -> None:
    at = app.open_app("performance")
    assert value(at, show.LINKED) == {"period", "methods", "highlight", "validation_years", "method"}
    bound = [p.name for p, tree in trees().items() for c in ast.walk(tree) if isinstance(c, ast.keyword)
             and c.arg == "bind"]  # fmt: skip
    assert bound == []  # only through show.linked


def test_a_link_opens_in_the_language_that_it_names() -> None:
    assert app.titles(app.open_app("risk", lang=ZH)) == ["风险与限额"]
    assert app.titles(app.open_app("risk", lang="fr")) == ["Risk and limits"]
    assert app.titles(app.open_app("risk")) == ["Risk and limits"]


def test_the_menu_and_the_title_of_the_window_follow() -> None:
    at = app.open_app("overview", lang=ZH)
    assert CHINESE.search(at.title[0].value)
    assert {language.t(s) for s in pages.SECTIONS} == set(pages.SECTIONS)  # outside a visit: English
