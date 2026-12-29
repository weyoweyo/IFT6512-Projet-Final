"""E0: kernel bandwidth b and half-life tau by the tick loss of the B1 book's 5% VaR (spec 09 §7).
Section 3 of the report (the chosen pair).

Usage:  uv run python scripts/10_e0.py [--quick]
Writes results/e0/ (tickloss.csv, qlike.csv, choice.json, the B1 validation run) and selects (b, tau).
"""

from spmm.cli import context, parser, show
from spmm.experiments import e0

if __name__ == "__main__":
    ctx = context(parser(__doc__).parse_args())
    out = e0.run(ctx)
    show(out["table"])
    show(out["choice"])
