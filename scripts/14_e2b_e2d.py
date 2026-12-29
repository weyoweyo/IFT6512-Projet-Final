"""E2b (VSS and EVPI along the SP run of E2c) and E2d (VSS against fund size).
Table 6 of the report.

Usage:  uv run python scripts/14_e2b_e2d.py [--quick] [--processes 4]
Writes results/e2b/ and results/e2d/. Needs the SP run of E2c.
"""

from spmm.cli import context, parser, show
from spmm.experiments import e2b

if __name__ == "__main__":
    ctx = context(parser(__doc__).parse_args())
    b = e2b.run_e2b(ctx)
    show(b["summary"])
    print("WS <= RP <= EEV every week:", b["ordered"])
    show(e2b.run_e2d(ctx)["summary"])
