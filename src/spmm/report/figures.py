"""Figures of the final report (spec 17), built from ``results/`` only.

Static figures for print (PDF and PNG). Categorical colours follow a fixed slot order
(validated for colour-blind separation on the light surface); identity never relies
on colour alone: every line is labelled at its end and the tables give the numbers.
"""

from __future__ import annotations

import logging
from pathlib import Path

import matplotlib
import matplotlib.dates
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from spmm.paths import FIGURES, RESULTS, ensure  # noqa: E402

log = logging.getLogger(__name__)

SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT, TEXT2, GRID, SHADE = "#191919", "#666666", "#e6e6e6", "#efefef"
_METHODS = ["B1", "B2", "B3", "CC", "SP", "SP-CVaR", "SP-MS"]
METHOD_COLOR = dict(zip(_METHODS, SLOTS[: len(_METHODS)], strict=True))  # fixed slot order


def _style() -> None:
    plt.rcParams.update(
        {
            "font.size": 9,
            "axes.edgecolor": TEXT2,
            "axes.labelcolor": TEXT,
            "xtick.color": TEXT2,
            "ytick.color": TEXT2,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.color": GRID,
            "grid.linewidth": 0.6,
            "lines.linewidth": 1.5,
            "lines.markersize": 6,
            "legend.frameon": False,
            "figure.dpi": 150,
            "savefig.bbox": "tight",
            "text.color": TEXT,
        }
    )


def _save(fig, name: str, out: Path | None) -> Path:
    out = ensure(out or FIGURES)
    fig.savefig(out / f"{name}.pdf")
    fig.savefig(out / f"{name}.png")
    plt.close(fig)
    return out / f"{name}.pdf"


def _end_label(ax, x, y, text: str) -> None:
    ax.annotate(
        text,
        (x, y),
        xytext=(4, 0),
        textcoords="offset points",
        va="center",
        fontsize=8,
        color=TEXT,
        annotation_clip=False,
    )


def _end_labels(ax, items: list[tuple[object, float, str]], min_gap_pt: float = 9.0) -> None:
    """Labels at line ends, pushed apart vertically so that none overlap."""
    if not items:
        return
    fig = ax.figure
    fig.canvas.draw()
    to_disp = ax.transData.transform
    pts = []
    for x, y, text in items:
        xd = matplotlib.dates.date2num(x) if isinstance(x, (pd.Timestamp, np.datetime64)) else x
        pts.append((to_disp((xd, y))[1], x, y, text))
    pts.sort(key=lambda p: p[0])
    gap = min_gap_pt * fig.dpi / 72.0
    placed = []
    for yd, x, y, text in pts:
        target = max(yd, placed[-1] + gap) if placed else yd
        placed.append(target)
        ax.annotate(
            text,
            (x, y),
            xytext=(6, (target - yd) * 72.0 / fig.dpi),
            textcoords="offset points",
            va="center",
            fontsize=8,
            color=TEXT,
            annotation_clip=False,
        )


def _plain_log_axis(ax) -> None:
    fmt = matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}")
    ax.yaxis.set_major_formatter(fmt)
    ax.yaxis.set_minor_formatter(fmt)


def _shade_stress(ax, dates: pd.Series, regime: pd.Series) -> None:
    d = pd.to_datetime(dates).to_numpy()
    on = regime.to_numpy() == 1
    for i in np.flatnonzero(on):
        end = d[i + 1] if i + 1 < len(d) else d[i]
        ax.axvspan(d[i], end, color=SHADE, lw=0, zorder=0)


# ----------------------------------------------------------------------------- Figure 1: E2a
def figure1_saa(root: Path = RESULTS, out: Path | None = None):
    p = root / "e2a" / "summary.csv"
    if not p.exists():
        return None
    df = pd.read_csv(p)
    _style()
    fig, ax = plt.subplots(figsize=(5, 3.2))
    for k, (scheme, g) in enumerate(df.groupby("scheme")):
        g = g.sort_values("N")
        ax.plot(g.N, g.gap_mean_bp, marker="o", color=SLOTS[k], label=scheme)
        _end_label(ax, g.N.iloc[-1], g.gap_mean_bp.iloc[-1], scheme)
    ax.set_xscale("log")
    ax.set_xlabel("sample size N")
    ax.set_ylabel("mean optimality gap on $P_t$ (bp of NAV)")
    ax.legend(loc="upper right")
    ax.set_title("Figure 1. Gap of the sampled book against N (E2a)", loc="left", fontsize=9)
    return _save(fig, "figure1_saa", out)


# ----------------------------------------------------------------------------- Figure 2: E2c
def figure2_risk(root: Path = RESULTS, out: Path | None = None):
    p = root / "e2c" / "summary.csv"
    if not p.exists():
        return None
    df = pd.read_csv(p)
    _style()
    fig, ax = plt.subplots(figsize=(5, 3.4))
    for k, (rec, g) in enumerate(df.groupby("recourse")):
        g = g.sort_values("lam")
        name = "with recourse" if rec else "static"
        ax.plot(100 * g.cvar95, 100 * g.net_annual_return, marker="o", color=SLOTS[k], label=name)
        for _, r in g.iterrows():
            ax.annotate(
                f"λ={r.lam:g}",
                (100 * r.cvar95, 100 * r.net_annual_return),
                xytext=(4, 4),
                textcoords="offset points",
                fontsize=7,
                color=TEXT2,
            )
    ax.set_xlabel("realized weekly 95% CVaR (%)")
    ax.set_ylabel("net annual return (%)")
    ax.legend(loc="best")
    ax.set_title("Figure 2. Return against tail risk, validation (E2c)", loc="left", fontsize=9)
    return _save(fig, "figure2_risk", out)


# ----------------------------------------------------------------------------- Figure 3: E3a
def figure3_algorithms(root: Path = RESULTS, out: Path | None = None):
    p = root / "e3a" / "history.parquet"
    if not p.exists():
        return None
    h = pd.read_parquet(p)
    first = h[h.per_regime == 4].date.iloc[0]
    h = h[(h.date == first) & (h.per_regime == 4)]
    ph = [m for m in h.method.unique() if m.startswith("PH")]
    fixed = [m for m in ph if "fixed 1x" in m] or [m for m in ph if "fixed" in m]
    pick = fixed[:1] + [m for m in ph if "adaptive" in m][:1]
    _style()
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.6))
    ax = axes[0]
    for k, m in enumerate(pick):
        g = h[h.method == m]
        ax.plot(g.iter, g.dP, color=SLOTS[2 * k], label=f"{m}: ΔP")
        ax.plot(g.iter, g.dD, color=SLOTS[2 * k + 1], label=f"{m}: ΔD", linestyle="--")
    ax.set_yscale("log")
    ax.set_xlabel("iteration")
    ax.set_ylabel("squared distance")
    ax.legend(fontsize=6, loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2)
    ax.set_title("PH: primal and dual change", loc="left", fontsize=9)
    ax = axes[1]
    for k, m in enumerate(pick):
        g = h[h.method == m]
        ax.plot(g.iter, g.rho, color=SLOTS[2 * k], label=m.replace("PH ", ""))
    ax.legend(fontsize=6, loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2)
    ax.set_yscale("log")
    ax.set_xlabel("iteration")
    ax.set_ylabel("penalty ρ")
    ax.set_title("PH: penalty", loc="left", fontsize=9)
    ax = axes[2]
    g = h[h.method == "SDDP"]
    if not g.empty:
        ax.plot(g.iter, g.lower, color=SLOTS[0], label="lower bound")
        ax.plot(g.iter, g.upper, color=SLOTS[1], label="exact upper bound")
        stat = g.sample_mean - g.sample_halfwidth
        ax.plot(g.iter, stat, color=SLOTS[6], linestyle=":", label="statistical bound")
        k0 = min(3, len(g) - 1)
        lo = min(g.lower.iloc[k0:].min(), stat.iloc[k0:].min())
        hi = max(g.upper.iloc[k0:].max(), stat.iloc[k0:].max())
        pad = max(1.0, 0.1 * (hi - lo))
        ax.set_ylim(lo - pad, hi + pad)
        ax.legend(fontsize=6, loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2)
    ax.set_xlabel("iteration")
    ax.set_ylabel("bp of W0")
    ax.set_title("SDDP bounds", loc="left", fontsize=9)
    for a in axes:
        a.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    fig.suptitle(f"Figure 3. Convergence on the {first} tree (E3a)", x=0.01, ha="left", fontsize=9)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    return _save(fig, "figure3_algorithms", out)


# ----------------------------------------------------------------------------- Figure 4: E3c
def figure4_trees(root: Path = RESULTS, out: Path | None = None):
    p = root / "e3c" / "summary.csv"
    if not p.exists():
        return None
    df = pd.read_csv(p)
    _style()
    fig, ax = plt.subplots(figsize=(7, 3.2))
    x = np.arange(len(df))
    names = ["BETA", "TREND", "CARRY", "COUNTRY", "SECTOR"]
    for k in range(5):
        ax.errorbar(
            x + (k - 2) * 0.12,
            df[f"a{k}_mean"],
            yerr=df[f"a{k}_sd"],
            fmt="o",
            color=SLOTS[k],
            label=names[k],
            markersize=4,
            capsize=2,
            lw=1,
        )
    ax.set_xticks(x, [str(d) for d in df.date], rotation=45, ha="right", fontsize=7)
    ax.set_ylabel("root weight (fraction of wealth)")
    ax.legend(ncol=5, fontsize=7, loc="upper left")
    lam = f" at λ_ms = {df.lam_ms.iloc[0]:g}" if "lam_ms" in df else ""
    ax.set_title(
        f"Figure 4. Root allocation over 20 trees per date{lam}, mean ± sd (E3c)", loc="left", fontsize=9
    )
    return _save(fig, "figure4_trees", out)


# ----------------------------------------------------------------------------- Figure 5: E4
def _nav_series(root: Path, method: str) -> pd.DataFrame | None:
    parts = []
    for period in ("validation", "test"):
        p = root / "e4" / f"{method}_{period}" / "daily.parquet"
        if p.exists():
            parts.append(pd.read_parquet(p)[["nav"]].assign(period=period))
    if not parts:
        return None
    df = pd.concat(parts)
    return df[~df.index.duplicated(keep="first")]


def figure5_nav(root: Path = RESULTS, out: Path | None = None, methods=tuple(METHOD_COLOR)):
    series = {m: _nav_series(root, m) for m in methods}
    series = {m: s for m, s in series.items() if s is not None}
    if not series:
        return None
    _style()
    fig, ax = plt.subplots(figsize=(8, 4))
    wk = root / "e4" / "B1_validation" / "weekly.parquet"
    if wk.exists():
        w = pd.read_parquet(wk)
        _shade_stress(ax, w.date, w.regime)
    for m, s in series.items():
        ax.plot(s.index, s.nav / 1e6, color=METHOD_COLOR[m], label=m)
    test = [s[s.period == "test"].index.min() for s in series.values() if (s.period == "test").any()]
    if test:
        ax.axvline(min(test), color=TEXT2, lw=0.8, linestyle="--")
        ax.annotate(
            "test period",
            (min(test), ax.get_ylim()[1]),
            xytext=(4, -10),
            textcoords="offset points",
            fontsize=8,
            color=TEXT2,
        )
    ax.set_yscale("log")
    _plain_log_axis(ax)
    _end_labels(ax, [(s.index[-1], s.nav.iloc[-1] / 1e6, m) for m, s in series.items()])
    ax.set_ylabel("NAV ($ million, log scale)")
    ax.legend(ncol=4, fontsize=7, loc="upper left")
    ax.set_title("Figure 5. NAV of the seven methods; stress weeks shaded (E4)", loc="left", fontsize=9)
    return _save(fig, "figure5_nav", out)


def figure_drawdowns(root: Path = RESULTS, out: Path | None = None, methods=tuple(METHOD_COLOR)):
    series = {m: _nav_series(root, m) for m in methods}
    series = {m: s for m, s in series.items() if s is not None}
    if not series:
        return None
    _style()
    fig, ax = plt.subplots(figsize=(8, 3))
    for m, s in series.items():
        dd = 100 * (s.nav / s.nav.cummax() - 1)
        ax.plot(s.index, dd, color=METHOD_COLOR[m], label=m, lw=1)
    ax.set_ylabel("drawdown (%)")
    ax.legend(ncol=7, fontsize=7, loc="lower left")
    ax.set_title("Drawdowns (E4)", loc="left", fontsize=9)
    return _save(fig, "figure_drawdowns", out)


def figure_vss(root: Path = RESULTS, out: Path | None = None):
    p = root / "e2b" / "raw.csv"
    if not p.exists():
        return None
    df = pd.read_csv(p, parse_dates=["date"])
    _style()
    fig, ax = plt.subplots(figsize=(8, 3))
    _shade_stress(ax, df.date, df.regime)
    ax.plot(df.date, df.VSS_lam_bp, color=SLOTS[0], label="VSS at the selected λ")
    ax.plot(df.date, df.VSS_bp, color=SLOTS[1], label="VSS at λ = 0")
    ax.set_ylabel("bp of NAV")
    ax.legend(fontsize=7, loc="upper left")
    ax.set_title("VSS along the SP validation run; stress weeks shaded (E2b)", loc="left", fontsize=9)
    return _save(fig, "figure_vss", out)


def figure_timing(root: Path = RESULTS, out: Path | None = None):
    p = root / "e3a" / "summary.csv"
    if not p.exists():
        return None
    df = pd.read_csv(p)
    df["family"] = df.method.str.split().str[0]
    df = df[df.method.isin(["EF", "SDDP"]) | df.method.str.contains("adaptive zeta=0.1")]
    _style()
    fig, ax = plt.subplots(figsize=(5, 3.2))
    for k, (fam, g) in enumerate(df.groupby("family")):
        g = g.groupby("paths").time.mean().reset_index()
        ax.plot(g.paths, g.time, marker="o", color=SLOTS[k], label=fam)
        _end_label(ax, g.paths.iloc[-1], g.time.iloc[-1], fam)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("paths in the tree")
    ax.set_ylabel("time (s)")
    ax.legend(fontsize=7)
    ax.set_title("Solve time against tree size (E3a)", loc="left", fontsize=9)
    return _save(fig, "figure_timing", out)


def build_all(root: Path = RESULTS, out: Path | None = None) -> list:
    made = [
        f(root, out)
        for f in (
            figure1_saa,
            figure2_risk,
            figure3_algorithms,
            figure4_trees,
            figure5_nav,
            figure_drawdowns,
            figure_vss,
            figure_timing,
        )
    ]
    return [m for m in made if m is not None]
