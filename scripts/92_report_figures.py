"""Write the report's Figures 1-5 (reports/figures/*.pdf, and PNG copies) from the raw results/.

Usage:  uv run python scripts/92_report_figures.py
The notebook calls build(root, out) to draw the same figures from a run folder instead.
Run after scripts/40_e4.py (test) and 23_random_draws.py. Same colours and styles as
spmm.report.figures; the differences are for print in the report only:
  * no "Figure N." title inside the picture (the LaTeX caption carries it);
  * end labels that never overlap (Figure 1) and one label for points that coincide (Figure 2);
  * plain-English axis labels, and the names of the algorithms used in the report (Figure 3);
  * Figure 4 shows the leverage asked by each tree, and adds the trees at the setting of SP-MS
    (results/draws/trees.csv) to those of E3c;
  * Figure 5 is taller and shades the stress weeks of both periods (the library version, frozen
    with the code before the test run, shades the validation weeks only).
This script is outside src/, so it does not change the code version recorded at the freeze.
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from spmm.paths import RESULTS, ROOT
from spmm.report import figures as F

OUT = ROOT / "reports" / "figures"
# legend texts of the library and their names in the report (multiples of the reference penalty)
NAMES = {
    " zeta=0.01": ", from 0.1×",
    " zeta=0.1": ", from 1×",
    " zeta=0.5": ", from 5×",
    "fixed 0.1x": "fixed 0.1×",
    "fixed 1x": "fixed 1×",
    "fixed 10x": "fixed 10×",
}


def _no_title_save(fig, name, out):
    """Drop the "Figure N. ..." title drawn inside the picture, use the report's names in the
    legends, then save as the library does."""
    for ax in fig.axes:
        if ax.get_title(loc="left").startswith("Figure"):
            ax.set_title("", loc="left")
        for text in ax.get_legend().get_texts() if ax.get_legend() else ():
            for old, new in NAMES.items():
                text.set_text(text.get_text().replace(old, new))
    sup = fig._suptitle
    if sup is not None and sup.get_text().startswith("Figure"):
        sup.set_text("")
        fig.tight_layout()
    return _library_save(fig, name, out)


_library_save = F._save


def figure1(root, out):
    df = pd.read_csv(root / "e2a" / "summary.csv")
    F._style()
    fig, ax = plt.subplots(figsize=(5, 3.0))
    ends = []
    for k, (scheme, g) in enumerate(df.groupby("scheme")):
        g = g.sort_values("N")
        ax.plot(g.N, g.gap_mean_bp, marker="o", color=F.SLOTS[k], label=f"{scheme} sample")
        ends.append((g.N.iloc[-1], g.gap_mean_bp.iloc[-1], scheme))
    ax.set_xscale("log")
    ax.set_xticks([100, 250, 500, 1000, 2000], ["100", "250", "500", "1,000", "2,000"])
    ax.minorticks_off()
    F._end_labels(ax, ends)
    ax.set_xlabel("number of sampled scenarios N")
    ax.set_ylabel("mean gap to the true optimum (bp of NAV)")
    ax.legend(loc="upper right")
    return _library_save(fig, "figure1_saa", out)


def figure2(root, out):
    df = pd.read_csv(root / "e2c" / "summary.csv")
    F._style()
    fig, ax = plt.subplots(figsize=(5, 3.2))
    points = []
    for k, (rec, g) in enumerate(df.groupby("recourse")):
        g = g.sort_values("lam")
        name = "with planned forced trades" if rec else "static (no forced trades)"
        x, y = 100 * g.cvar95, 100 * g.net_annual_return
        ax.plot(x, y, marker="o", color=F.SLOTS[k], label=name)
        points += list(zip(x, y, g.lam, strict=True))
    groups: list[list] = []  # points closer than 0.15 percentage point share one label
    for x, y, lam in points:
        for grp in groups:
            if abs(grp[0][0] - x) < 0.15 and abs(grp[0][1] - y) < 0.15:
                grp.append((x, y, lam))
                break
        else:
            groups.append([(x, y, lam)])
    for grp in groups:
        lams = sorted({lam for _, _, lam in grp})
        text = "λ = " + ", ".join(f"{v:g}" for v in lams)
        x, y = grp[0][0], grp[0][1]
        ax.annotate(text, (x, y), xytext=(5, 5), textcoords="offset points", fontsize=7, color=F.TEXT2)
    ax.set_xlabel("average loss in the worst 5% of weeks (CVaR, %)")
    ax.set_ylabel("net return per year (%)")
    ax.legend(loc="upper right")
    return _library_save(fig, "figure2_risk", out)


def figure4(root, out):
    """Leverage that each random tree asks for today: one dot per tree, two settings."""
    first = pd.read_csv(root / "e3c" / "raw.csv").rename(columns={"L_t": "cap"})
    series = [(r"$H=3$, $\lambda_{ms}=0$", first)]
    if (root / "draws" / "trees.csv").exists():
        used = pd.read_csv(root / "draws" / "trees.csv")
        setting = rf"$H={used.H[0]}$, $\lambda_{{ms}}={used.lam_ms[0]:g}$ (setting of SP-MS)"
        series.append((setting, used))
    dates = list(dict.fromkeys(first.date))
    F._style()
    fig, ax = plt.subplots(figsize=(4.8, 2.6))
    for k, (label, t) in enumerate(series):
        spread = 0.26 * ((t.tree - 1) / max(1, t.tree.max() - 1) - 0.5)  # side by side, by tree number
        x = t.date.map(dates.index) + (0.4 * k - 0.2) + spread
        ax.scatter(x, t.cap, s=11, color=F.SLOTS[k], edgecolor="white", linewidth=0.3, label=label, zorder=3)
    ax.set_xticks(np.arange(len(dates)), dates, rotation=45, ha="right", rotation_mode="anchor", fontsize=7.5)
    ax.grid(False, axis="x")
    ax.set_ylabel("leverage asked for today")
    ax.legend(ncol=2, fontsize=8, loc="lower center", bbox_to_anchor=(0.45, 1.0), handletextpad=0.1)
    return _library_save(fig, "figure4_trees", out)


def figure5(root, out):
    series = {m: F._nav_series(root, m) for m in F.METHOD_COLOR}
    series = {m: s for m, s in series.items() if s is not None}
    F._style()
    fig, ax = plt.subplots(figsize=(8, 4.9))
    for period in ("validation", "test"):
        wk = root / "e4" / f"B1_{period}" / "weekly.parquet"
        if wk.exists():
            w = pd.read_parquet(wk)
            F._shade_stress(ax, w.date, w.regime)
    for m, s in series.items():
        ax.plot(s.index, s.nav / 1e6, color=F.METHOD_COLOR[m], label=m, lw=1.2)
    test = [s[s.period == "test"].index.min() for s in series.values() if (s.period == "test").any()]
    if test:
        ax.axvline(min(test), color=F.TEXT2, lw=0.8, linestyle="--")
        for text, dx, ha in (("← validation", -4, "right"), ("test →", 4, "left")):
            ax.annotate(
                text,
                (min(test), ax.get_ylim()[1]),
                xytext=(dx, -10),
                textcoords="offset points",
                fontsize=8,
                color=F.TEXT2,
                ha=ha,
            )
    ax.set_yscale("log")
    F._plain_log_axis(ax)
    F._end_labels(ax, [(s.index[-1], s.nav.iloc[-1] / 1e6, m) for m, s in series.items()])
    ax.set_ylabel("NAV ($ million, log scale)")
    ax.legend(ncol=7, fontsize=8, loc="lower left", bbox_to_anchor=(0, 1.0))  # above the plot
    return _library_save(fig, "figure5_nav", out)


def build(root=RESULTS, out=OUT) -> list:
    """Draw Figures 1-5 from the results in ``root`` into ``out`` (PDF and PNG)."""
    F._save = _no_title_save  # Figure 3: the library code, without the title inside
    try:
        return [
            figure1(root, out),
            figure2(root, out),
            F.figure3_algorithms(root, out),
            figure4(root, out),
            figure5(root, out),
        ]
    finally:
        F._save = _library_save


if __name__ == "__main__":
    for p in build():
        print(p)
