"""Write the LaTeX bodies of the report's tables (reports/tables/*.tex) from results/tables/*.csv.

Usage:  uv run python scripts/91_report_tables.py
The notebook calls build(src, out) to write the same files from a run folder instead.
Run after scripts/90_report.py. The numbers of the report's Tables 2 and 4-10 come from here, so
none is typed by hand (Tables 1 and 3 hold no result). The table frames (caption, column heads) are
in reports/main.tex. The file names keep the numbers of results/tables/, not those of the report.
"""

from __future__ import annotations

import argparse
import math
import re
from pathlib import Path

import pandas as pd

from spmm.models.tree import SHAPES
from spmm.paths import RESULTS, ROOT

SRC = RESULTS / "tables"
OUT = ROOT / "reports" / "tables"
METHODS = ["B1", "B2", "B3", "CC", "SP", "SP-CVaR", "SP-MS"]
# the adaptive penalty starts from a multiple of the reference penalty: zeta = 0.1 gives 1 x
STARTS = {"zeta=0.01": "0.1x", "zeta=0.1": "1x", "zeta=0.5": "5x"}


def f(x: float, d: int = 2, pct: bool = False, sign: bool = False) -> str:
    """A number for the report: fixed decimals, minus sign in math mode, dash if missing."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "--"
    v = 100 * x if pct else x
    if abs(v) < 0.5 * 10 ** (-d):
        v = 0.0
    s = f"{v:+.{d}f}" if sign else f"{v:.{d}f}"
    return s.replace("-", "$-$")


def algorithm(method: str) -> str:
    """Name of an algorithm in the report: "PH adaptive zeta=0.1" is "PH adaptive, from 1x"."""
    head, _, zeta = method.rpartition(" ")
    name = f"{head}, from {STARTS[zeta]}" if zeta in STARTS else method
    return re.sub(r"([\d.]+)x$", r"$\1\\times$", name)


def write(out: Path, name: str, lines: list[str]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{name}.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


def table2(src: Path, out: Path) -> None:
    t = pd.read_csv(src / "table2_sleeves.csv")
    burn, val = t[t.period != "2013-2019"].set_index("sleeve"), t[t.period == "2013-2019"].set_index("sleeve")
    rows = []
    for k in ["BETA", "TREND", "CARRY", "COUNTRY", "SECTOR"]:
        b, v = burn.loc[k], val.loc[k]
        rows.append(
            f"{k} & {f(b['gross Sharpe'])} & {f(v['gross Sharpe'])} & {f(v['net Sharpe'])} & "
            f"{f(v['cost bp/yr'], 0)} & {f(b['IC end'], 3)} & {f(v['IC end'], 3)} \\\\"
        )
    write(out, "table2_sleeves", rows)


def table3(src: Path, out: Path) -> None:
    t = pd.read_csv(src / "table3_chance.csv")
    rows = []
    for (form, eps), g in t.groupby(["form", "eps"], sort=True):
        c, s = g[g.kind == "calm"].iloc[0], g[g.kind == "stress"].iloc[0]
        name = "A (MILP)" if form == "A" else "B (CVaR)"
        rows.append(
            f"{name} & {f(eps, 0, pct=True)}\\% & {f(c.out_of_sample, 2, pct=True)} & "
            f"{f(s.out_of_sample, 2, pct=True)} & {f(c.cost_bp, 2)} & {f(s.cost_bp, 2)} & "
            f"{f(c.time_median, 2)} & {f(s.time_median, 2)} \\\\"
        )
    write(out, "table3_chance", rows)


def table4(src: Path, out: Path) -> None:
    t = pd.read_csv(src / "table4_saa.csv")
    p, m = t[t.scheme == "plain"].set_index("N"), t[t.scheme == "mean-matched"].set_index("N")
    rows = []
    for n in p.index:
        a, b = p.loc[n], m.loc[n]
        rows.append(
            f"{n:,} & {f(a.v_hat_mean_bp, 2)} $\\pm$ {f(a.v_hat_halfwidth_bp, 2)} & {f(a.gap_mean_bp, 2)} & "
            f"{f(a.gap_max_bp, 1)} & {f(a.time_mean, 2)} & {f(b.v_hat_mean_bp, 2)} & {f(b.gap_mean_bp, 2)} & "
            f"{f(b.time_mean, 2)} \\\\".replace(",", "{,}")
        )
    write(out, "table4_saa", rows)


def table5(src: Path, out: Path) -> None:
    t = pd.read_csv(src / "table5_vss.csv")
    names = {
        "VSS_bp": "VSS ($\\lambda = 0$)",
        "VSS_oos_bp": "VSS ($\\lambda = 0$), whole pool",
        "VSS_lam_bp": "VSS$_\\lambda$ ($\\lambda = 0.05$)",
        "EVPI_bp": "EVPI ($\\lambda = 0$)",
    }
    rows = []
    for q, label in names.items():
        a = t[(t.subset == "all") & (t.quantity == q)].iloc[0]
        s = t[(t.subset == "stress") & (t.quantity == q)]
        stress = s["mean"].iloc[0] if len(s) else math.nan  # a quick run may have no stress week
        rows.append(
            f"{label} & {f(a['mean'], 2)} & {f(a['median'], 2)} & {f(a.q05, 2)} & {f(a.q95, 2)} & "
            f"{f(a['share_above_0.01bp'], 0, pct=True)}\\% & {f(stress, 2)} \\\\"
        )
    write(out, "table5_vss", rows)
    z = pd.read_csv(src / "table5b_vss_size.csv")
    rows = []
    for nav, g in z.groupby("nav", sort=True):
        c, s = g[g.kind == "calm"].iloc[0], g[g.kind == "stress"].iloc[0]
        label = f"\\${nav / 1e9:g} billion" if nav >= 1e9 else f"\\${nav / 1e6:g} million"
        rows.append(
            f"{label} & {f(c.VSS_bp, 3)} & {f(s.VSS_bp, 3)} & {f(c.EVPI_bp, 0)} & {f(s.EVPI_bp, 0)} & "
            f"{f(c.forced_share, 0, pct=True)}\\% & {f(s.forced_share, 0, pct=True)}\\% \\\\"
        )
    write(out, "table5b_vss_size", rows)


def table6(src: Path, out: Path) -> None:
    t = pd.read_csv(src / "table6_lambda.csv")
    rows = []
    for _, r in t.iterrows():
        sharpe = math.nan if r.empty_share > 1 - 1e-9 else r.sharpe  # only cash: nothing to measure
        rows.append(
            f"{r.lam:g} & {'yes' if r.recourse else 'no (static)'} & {f(r.volatility, 1, pct=True)}\\% & "
            f"{f(sharpe, 2)} & {f(r.cvar95, 1, pct=True)}\\% & {f(r.empty_share, 0, pct=True)}\\% \\\\"
        )
    write(out, "table6_lambda", rows)
    h = pd.read_csv(src / "table6_H.csv")
    rows = []
    for H, g in h.groupby("H", sort=True):
        sizes = sorted({a + b for a, b in SHAPES[H]})  # outcomes per node at each stage
        cells = [f"{sizes[0]}--{sizes[-1]}" if len(sizes) > 1 else str(sizes[0])]
        for lam in sorted(g.lam_ms):
            r = g[g.lam_ms == lam].iloc[0]
            cells.append(f"{f(r.volatility, 1, pct=True)} / {f(r.cash_share, 0, pct=True)}")
        rows.append(f"{H} & " + " & ".join(cells) + " \\\\")
    write(out, "table6_H", rows)


def table7(src: Path, out: Path) -> None:
    t = pd.read_csv(src / "table7_algorithms.csv")
    small = t[t.paths == 512]
    dates = list(dict.fromkeys(small.date))
    code = {"Converged": "C", "Optimal": "C", "Limit": "L", "Infeasible": "N", "Wrong": "W"}
    rows = []
    for method in dict.fromkeys(small.method):
        cells = []
        for d in dates:
            r = small[(small.date == d) & (small.method == method)].iloc[0]
            gap = "0" if method == "EF" else f(r.gap_bp, 2 if abs(r.gap_bp) < 10 else 0)
            cells.append(f"{int(r.iterations)} & {gap} & {f(r.time, 1)} & {code[r.status]}")
        rows.append(f"{algorithm(method)} & " + " & ".join(cells) + " \\\\")
    write(out, "table7_algorithms", rows)
    big = t[t.paths > 512]
    rows = []
    for (d, paths), g in big.groupby(["date", "paths"], sort=False):
        cells = []
        for method in ["EF", "PH adaptive zeta=0.1", "SDDP"]:
            r = g[g.method == method].iloc[0]
            gap = "0" if method == "EF" else f(r.gap_bp, 2 if abs(r.gap_bp) < 10 else 0)
            cells.append(f"{int(r.iterations)} & {gap} & {f(r.time, 1)} & {code[r.status]}")
        rows.append(f"{d} ({paths:,}) & ".replace(",", "{,}") + " & ".join(cells) + " \\\\")
    write(out, "table7_large", rows)


def table8(src: Path, out: Path) -> None:
    spec = [
        ("Net return per year", "net_annual_return", 1, True),
        ("Volatility per year", "volatility", 1, True),
        ("Sharpe ratio", "sharpe", 2, False),
        ("Maximum drawdown", "max_drawdown", 1, True),
        ("CVaR of weekly loss (95\\%)", "cvar95", 1, True),
        ("Worst week", "worst_week", 1, True),
        ("Turnover per year ($\\times$ NAV)", "turnover", 1, False),
        ("Trading costs per year (bp)", None, 0, False),
        ("Mean leverage (risk-weighted)", "leverage_mean", 2, False),
        ("Weeks starting above a limit", "breach_freq", 0, True),
        ("Correlation with S\\&P 500", "sp500_corr", 2, False),
    ]
    for period in ["validation", "test"]:
        p = src / f"table8_{period}.csv"
        if not p.exists():
            print(f"no {p.name}: table skipped")
            continue
        t = pd.read_csv(p).set_index("measure")
        rows = []
        for label, key, d, pct in spec:
            if key is None:
                cost = sum(
                    t.loc[c]
                    for c in ["cost_spread_fee_bp", "cost_impact_bp", "cost_short_fee_bp", "cost_roll_bp"]
                )
                vals = [f(float(cost[m]), d) for m in METHODS]
            else:
                vals = [f(float(t.loc[key, m]), d, pct=pct) + ("\\%" if pct else "") for m in METHODS]
            rows.append(f"{label} & " + " & ".join(vals) + " \\\\")
        write(out, f"table8_{period}", rows)


def build(src: Path = SRC, out: Path = OUT) -> list[Path]:
    """Write every table body from the CSV files of ``src`` into ``out``."""
    for fn in (table2, table3, table4, table5, table6, table7, table8):
        fn(src, out)
    return sorted(out.glob("*.tex"))


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    for path in build():
        print(path)
