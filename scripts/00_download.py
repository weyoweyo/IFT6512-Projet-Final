"""Step 00: download the raw data once and freeze it under data/raw (spec 01 §3).

Usage:  uv run python scripts/00_download.py [--force]
Needs the internet. Sends only ticker symbols and public URLs.
"""

import argparse
import logging

from spmm.config import default_config
from spmm.data.download import download_all

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--force", action="store_true", help="download again even if a file exists")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    m = download_all(default_config(), force=args.force)
    print(f"{len(m['files'])} files frozen; manifest at data/raw/MANIFEST.json")
