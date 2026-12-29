"""E2a: sample size N of the two-stage model on the 24 dates (spec 12 §8).
Table 5 and Figure 1 of the report.

Usage:  uv run python scripts/11_e2a.py [--quick] [--processes 4]
Writes results/e2a/ (raw.csv, summary.csv, choice.json) and selects N.
"""

from spmm.cli import context, parser, show
from spmm.experiments import e2a

if __name__ == "__main__":
    ctx = context(parser(__doc__).parse_args())
    out = e2a.run(ctx)
    show(out["summary"])
    show(out["choice"])
