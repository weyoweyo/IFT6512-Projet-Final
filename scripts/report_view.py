"""Rebuild the final report's tables, figures, quoted numbers and PDF from a results folder.

Used by ``notebooks/run_project.ipynb``. The tables shown are read from the LaTeX bodies written
by ``91_report_tables.py`` (the files that the report includes), so they have the same rounding
as the printed tables. Only the column heads are repeated here. The figures come from
``92_report_figures.py`` and the numbers quoted inside the sentences from ``93_report_numbers.py``.
"""

from __future__ import annotations

import importlib
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
from IPython.display import Image, Markdown, display

from spmm.paths import ROOT
from spmm.report import figures as library_figures
from spmm.report import tables as library_tables

report_tables = importlib.import_module("91_report_tables")
report_figures = importlib.import_module("92_report_figures")
report_numbers = importlib.import_module("93_report_numbers")

METHODS = report_tables.METHODS
SOLVE = ["it.", "gap", "s", "status"]


class Report:
    """The report's content computed from ``root`` (raw results) and written under ``folder``."""

    def __init__(self, ctx, root: Path, folder: Path) -> None:
        self.ctx, self.root, self.folder = ctx, root, folder
        self.csv = folder / "tables"
        self.tables, self.figures = folder / "report" / "tables", folder / "report" / "figures"
        library_tables.build_all(ctx.market, ctx.signals, root=root, out=self.csv)
        report_tables.build(self.csv, self.tables)
        report_figures.build(root, self.figures)

    @property
    def has_test(self) -> bool:
        return (self.tables / "table8_test.tex").exists()

    # ------------------------------------------------------------------------- display
    def body(self, name: str, columns: list) -> pd.DataFrame:
        """A table body of the report as a data frame; the first column becomes the index."""
        lines = (self.tables / f"{name}.tex").read_text(encoding="utf-8").splitlines()
        rows = [[_plain(c) for c in re.split(r"(?<!\\)&", ln.removesuffix("\\\\"))] for ln in lines if ln]
        table = pd.DataFrame([r[1:] for r in rows], index=[r[0] for r in rows], columns=columns)
        return table

    def table(self, title: str, name: str, columns: list) -> None:
        display(Markdown(f"**{title}**"))
        display(self.body(name, columns))

    def figure(self, title: str, name: str, width: int = 720) -> None:
        display(Markdown(f"**{title}**"))
        display(Image(filename=str(self.figures / f"{name}.png"), width=width))

    def algorithms(self) -> None:
        """Table 8: one block of four columns per tree."""
        t = pd.read_csv(self.csv / "table7_algorithms.csv")
        dates = list(dict.fromkeys(t[t.paths == 512].date))
        columns = pd.MultiIndex.from_product([dates, SOLVE])
        self.table("Table 8. Three ways to solve Model 3 on 512-path trees", "table7_algorithms", columns)
        if (t.paths > 512).any():
            columns = pd.MultiIndex.from_product([["EF", "PH adaptive, from 1×", "SDDP"], SOLVE])
            self.table("Table 8, bottom. Larger trees: date (number of paths)", "table7_large", columns)
        print(
            "status: C converged, L iteration limit, N disagreement not removed, W stopped at a wrong point"
        )

    def numbers(self) -> pd.DataFrame:
        """The numbers quoted inside the sentences of the report: this run beside the submitted one."""
        keys = ["section", "statement"]
        run = report_numbers.build(self.ctx, self.root, self.tables)
        path = ROOT / "reports" / "tables" / report_numbers.NAME
        submitted = pd.read_csv(path, dtype={"section": str}, keep_default_na=False)
        table = submitted.merge(run[[*keys, "value"]], on=keys, how="left", suffixes=("", " of this run"))
        new = run.merge(submitted[keys], on=keys, how="left", indicator=True).query("_merge == 'left_only'")
        table = table.rename(columns={"value": "submitted", "value of this run": "this run"})
        ours, theirs = table["this run"], table["submitted"]
        clock = table.statement.str.contains("time")
        same = np.isclose(ours, theirs, rtol=1e-6, atol=1e-6)
        done = ours.notna() & ~clock
        print(
            f"{len(table)} numbers: {(done & same).sum()} reproduced, {(done & ~same).sum()} different, "
            f"{ours.isna().sum()} not computed in this run, {clock.sum()} computing time (not compared)"
        )
        if self.ctx.quick:
            print("a quick run is expected to differ: few dates, 26 weeks per backtest, small samples")
        if len(new):
            print(f"{len(new)} numbers of this run are not in the submitted list: {list(new.statement)}")
        with pd.option_context("display.max_rows", None, "display.max_colwidth", None):
            shown = table[[*keys, "submitted", "this run", "unit"]].astype(object).fillna("")
            display(shown.set_index("section"))
        return table

    def extra_figures(self) -> None:
        """Three figures of the package that are not in the report."""
        for draw in ("figure_drawdowns", "figure_vss", "figure_timing"):
            path = getattr(library_figures, draw)(self.root, self.folder / "figures")
            if path is not None:
                display(Image(filename=str(path.with_suffix(".png")), width=720))

    # ------------------------------------------------------------------------- PDF
    def pdf(self) -> Path | None:
        """Compile the report's text with the tables and figures of this run."""
        if not self.has_test:
            print("PDF not built: Table 10 and Figure 5 need the test period")
            return None
        out = self.folder / "report"
        for name in ("main.tex", "references.bib"):
            shutil.copy2(ROOT / "reports" / name, out / name)
        if shutil.which("tectonic"):
            command = ["tectonic", "-X", "compile", "main.tex"]
        elif shutil.which("latexmk"):
            command = ["latexmk", "-pdf", "-interaction=nonstopmode", "main.tex"]
        else:
            print(f"no LaTeX found: compile {out / 'main.tex'} on Overleaf, or install tectonic")
            return None
        run = subprocess.run(command, cwd=out, capture_output=True, text=True)
        if run.returncode:
            print("LaTeX failed:\n" + (run.stderr or run.stdout)[-2000:])
            return None
        return out / "main.pdf"


def _plain(cell: str) -> str:
    """A LaTeX cell as plain text."""
    cell = cell.replace("\\$", "USD ")
    for tex, text in (
        ("\\lambda", "λ"),
        ("\\zeta", "ζ"),
        ("\\pm", "±"),
        ("\\times", "×"),
        ("\\%", "%"),
        ("\\&", "&"),
        ("{,}", ","),
        ("$-$", "−"),
        ("--", "–"),
        ("$", ""),
    ):
        cell = cell.replace(tex, text)
    return cell.strip()
