"""Words that come with the data, forms with a number in them, and the words of the address."""

from __future__ import annotations

import re

MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
SHORT = "|".join(m[:3] for m in MONTHS)
LONG = "|".join(MONTHS)

TEXTS = {
    "one": "1",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "above": "高于",
    "It": "它",
    "on": "打开",
    "0 or 1": "0 或 1",
    "sectors": "行业",
    "countries": "国家",
    "commodities": "商品",
    "index futures": "股指期货",
    "treasury futures": "国债期货",
    "equity": "股票",
    "Treasury futures": "国债期货",
    "ETF": "ETF",
    "future": "期货",
}


def _money(amount: str, unit: str) -> str:
    """$2.5 billion is 25 亿美元, $100 million is 1 亿美元"""
    millions = float(amount.replace(",", "")) * (1000 if unit == "billion" else 1)
    return f"{millions / 100:g} 亿美元" if millions >= 100 else f"{millions * 100:g} 万美元"


BUILDS = {"site build": "网站版本", "git checkout": "git 仓库"}


def _month(name: str) -> int:
    return [m[:3] for m in MONTHS].index(name[:3]) + 1


NUMBER = r"[−+-]?[\d.,]+%?"
PATTERNS = tuple(
    (re.compile(pattern), chinese)
    for pattern, chinese in (
        (r"(\d{4}-\d{2}-\d{2}),? (calm|stress)", lambda d, kind: f"{d} {kind}"),
        (rf"({NUMBER}) min", lambda n: f"{n} 分钟"),
        (rf"({NUMBER}) s", lambda n: f"{n} 秒"),
        (r"([≠…✗✓]) (.+)", lambda sign, said: f"{sign} {said}"),
        (r"less than (.+)", lambda n: f"不到 {n}"),
        (r"(A|B), (.+)", lambda form, kind: f"{form}，{kind}"),
        (  # one number at a time: the words of a group are translated again
            rf"({NUMBER}|∞)([,;]) ((?:{NUMBER}|∞)(?:[,;] .+)?)",
            lambda first, mark, others: f"{first}{'、' if mark == ',' else '；'}{others}",
        ),
        (r"other draw (\d+)", lambda n: f"另一次抽样 {n}"),
        (rf"({NUMBER}) (?:possible weeks|scenarios)", lambda n: f"{n} 个情景"),
        (rf"({NUMBER}) times the NAV", lambda n: f"NAV 的 {n} 倍"),
        (rf"\$({NUMBER}) (billion|million)", _money),
        (rf"in ({NUMBER}) weeks", lambda n: f"{n} 周后"),
        (rf"({NUMBER}) to ({NUMBER})", lambda low, high: f"{low} 到 {high}"),
        (rf"({NUMBER}) and ({NUMBER})", lambda a, b: f"{a} 和 {b}"),
        (r"same book, (\d+) instruments held; (.+)", lambda n, time: f"同样的持仓，{n} 个品种；{time}"),
        (
            r"largest difference (.+) of NAV, (\d+) instruments held; (.+)",
            lambda gap, n, time: f"最多相差 NAV 的 {gap}，{n} 个品种；{time}",
        ),
        (
            r"(\d+) files, ([\d.]+) MB, manifest (\w+): (.+)",
            lambda n, size, code, said: f"{n} 个文件，{size} MB，清单 {code}：{said}",
        ),
        (r"research code (\w+), settings (\w+)", lambda code, settings: f"研究代码 {code}，参数 {settings}"),
        (
            r"(\w+) \(frozen by the study: (\w+)\)",
            lambda here, study: f"{here}（研究冻结的版本：{study}）",
        ),
        (
            r"minimize (.+) subject to (.+): value ([^,]+), expected ([^,;]+)(?:, at (\(.+?\)))?(?:; (.+ ms))?",
            lambda what, limits, found, expected, at, time: (
                f"最小化 {what}，约束 {limits}：得到 {found}，应为 {expected}"
                + (f"，解为 {at}" if at else "")
                + (f"；{time}" if time else "")
            ),
        ),
        (
            r"(\w+)( with uncommitted changes)? \((site build|git checkout|unknown)\)",
            lambda commit, dirty, source: (
                f"{commit}{'，有未提交的修改' if dirty else ''}（{BUILDS.get(source, '来源未知')}）"
            ),
        ),
        (r"net (.+), (long|short)", lambda what, side: f"{what} 净{side}"),
        (r"(.+) \(chosen\)", lambda setting: f"{setting}（选定）"),
        (rf"(\d+) ({LONG}) (\d{{4}})", lambda d, m, y: f"{y} 年 {_month(m)} 月 {d} 日"),
        (rf"({LONG}|{SHORT}) (\d{{4}})", lambda m, y: f"{y} 年 {_month(m)} 月"),
        (
            rf"((?:{SHORT}) \d{{4}}) to ((?:{SHORT}) \d{{4}})",
            lambda first, last: f"{first}至 {last}",
        ),
    )
)

# Words of the controls that stand in the address: their Chinese must lead back to one English word.
OPTIONS = frozenset(
    {
        "Validation",
        "Test",
        "Chance constraint",
        "Sample size",
        "Value of scenarios",
        "Risk aversion",
        "Number of stages",
        "Random trees",
        "As in the report",
        "Without the CVaR term",
        "Adaptive rule as published",
        "λ of SP-CVaR",
        "λ without forced trades",
        "λ_mv of B3",
        "ε of CC",
        "Wealth",
        "Leverage",
        "Books",
        "Limits",
        "Trades",
        "Scenarios",
        "Model",
        "Value of information",
        "its own book in the study",
        "cash",
        "as in the study",
        "calm",
        "stress",
    }
)
