"""E3b: value of stages, weekly sleeve-level simulation over (H, lambda_ms) (spec 15 E3b, D21).
Table 9 of the report.

Usage:  uv run python scripts/20_e3b.py [--quick] [--processes 4]
Writes results/e3b/ and selects H and lambda_ms. Run before E3a and E3c (D21).
"""

from spmm.cli import context, parser, show
from spmm.experiments import e3

if __name__ == "__main__":
    ctx = context(parser(__doc__).parse_args())
    out = e3.run_e3b(ctx)
    show(out["table"])
    show(out["choice"])
