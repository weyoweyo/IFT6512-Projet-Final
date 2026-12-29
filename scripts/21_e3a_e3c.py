"""E3a (extensive form, progressive hedging, SDDP; farmer test first) and E3c (tree quality).
Table 8, Figures 3 and 4 of the report.

Usage:  uv run python scripts/21_e3a_e3c.py [--quick] [--processes 4] [--only e3a|e3c]
Writes results/e3a/ and results/e3c/.
"""

from spmm.cli import context, parser, show
from spmm.experiments import e3

if __name__ == "__main__":
    p = parser(__doc__)
    p.add_argument("--only", choices=["e3a", "e3c"], default=None)
    args = p.parse_args()
    ctx = context(args)
    if args.only in (None, "e3a"):
        a = e3.run_e3a(ctx)
        show(a["farmer"])
        show(a["table"][["date", "paths", "method", "iterations", "time", "value", "gap_bp", "status"]])
    if args.only in (None, "e3c"):
        show(e3.run_e3c(ctx)["summary"])
