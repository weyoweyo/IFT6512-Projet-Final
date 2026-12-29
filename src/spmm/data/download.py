"""Download the raw data once and freeze it (spec 01 §2-3).

Every file is saved unchanged under ``data/raw/`` and described in
``data/raw/MANIFEST.json`` (source, URL or ticker, UTC time, rows, first and last
date, SHA-256). All later code reads only these frozen files.

Only ticker symbols and public URLs are sent to outside services.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import logging
import time
import zipfile
from pathlib import Path

import pandas as pd

from spmm.config import Config
from spmm.paths import RAW, ensure
from spmm.universe import ALL_DOWNLOAD

log = logging.getLogger(__name__)

FRENCH_MONTHLY_URL = (
    "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_CSV.zip"
)
GSW_URL = "https://www.federalreserve.gov/data/yield-curve-tables/feds200628.csv"
USER_AGENT = {"User-Agent": "Mozilla/5.0 (research script)"}
YAHOO_FIELDS = ["Open", "High", "Low", "Close", "Adj Close", "Volume", "Dividends", "Stock Splits"]


def yahoo_file(ticker: str, raw: Path = RAW) -> Path:
    """Path of the frozen Yahoo file of a ticker (``^VIX`` -> ``yahoo/VIX.csv``)."""
    safe = ticker.replace("^", "").replace("=", "_")
    return raw / "yahoo" / f"{safe}.csv"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _now() -> str:
    return dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def download_yahoo(ticker: str, start: str, end: str, retries: int = 3) -> pd.DataFrame:
    """Daily history of one ticker with ``auto_adjust=False`` and actions."""
    import yfinance as yf  # imported lazily: only the download step needs it

    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            df = yf.Ticker(ticker).history(start=start, end=end, auto_adjust=False, actions=True)
            if df is not None and len(df):
                df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
                df.index.name = "Date"
                for col in YAHOO_FIELDS:
                    if col not in df.columns:
                        df[col] = 0.0
                return df[YAHOO_FIELDS]
            last_err = RuntimeError("empty frame")
        except Exception as exc:  # network errors, rate limits
            last_err = exc
        time.sleep(2.0 * (attempt + 1))
    raise RuntimeError(f"Yahoo download failed for {ticker}: {last_err}")


def _get(url: str) -> bytes:
    import requests

    r = requests.get(url, headers=USER_AGENT, timeout=120)
    r.raise_for_status()
    return r.content


def download_all(cfg: Config, raw: Path = RAW, force: bool = False) -> dict:
    """Download every raw file that is not already frozen and write the manifest."""
    ensure(raw / "yahoo")
    manifest_path = raw / "MANIFEST.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {"files": {}}
    files = manifest.setdefault("files", {})

    for t in ALL_DOWNLOAD:
        path = yahoo_file(t, raw)
        if path.exists() and not force:
            continue
        log.info("downloading %s", t)
        df = download_yahoo(t, cfg.sample.history_start, cfg.sample.download_end)
        df.to_csv(path, float_format="%.10g")
        files[str(path.relative_to(raw))] = {
            "source": "Yahoo Finance via yfinance (auto_adjust=False, actions=True)",
            "ticker": t,
            "downloaded_utc": _now(),
            "rows": int(len(df)),
            "first": str(df.index[0].date()),
            "last": str(df.index[-1].date()),
        }

    for name, url in (
        ("french/F-F_Research_Data_Factors_CSV.zip", FRENCH_MONTHLY_URL),
        ("fed/feds200628.csv", GSW_URL),
    ):
        path = raw / name
        if path.exists() and not force:
            continue
        ensure(path.parent)
        log.info("downloading %s", url)
        path.write_bytes(_get(url))
        files[name] = {"source": url, "downloaded_utc": _now()}

    for rel, meta in files.items():
        meta["sha256"] = sha256(raw / rel)
    manifest["note"] = (
        "Raw files are saved unchanged. Yahoo rewrites adjusted prices after dividends, "
        "so a new download does not reproduce these hashes."
    )
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True))
    return manifest


def verify_manifest(raw: Path = RAW) -> list[str]:
    """Names of frozen files whose hash no longer matches the manifest."""
    manifest = json.loads((raw / "MANIFEST.json").read_text())
    return [rel for rel, meta in manifest["files"].items() if sha256(raw / rel) != meta["sha256"]]


# --------------------------------------------------------------------------- parsers
def read_yahoo(ticker: str, raw: Path = RAW) -> pd.DataFrame:
    df = pd.read_csv(yahoo_file(ticker, raw), index_col=0, parse_dates=True)
    df.index.name = "Date"
    return df.sort_index()


def read_french_monthly(raw: Path = RAW) -> pd.Series:
    """Monthly RF in percent per month, indexed by month period (D2)."""
    z = zipfile.ZipFile(io.BytesIO((raw / "french" / "F-F_Research_Data_Factors_CSV.zip").read_bytes()))
    txt = z.read(z.namelist()[0]).decode("latin-1").splitlines()
    rows = []
    for line in txt:
        parts = [p.strip() for p in line.split(",")]
        # monthly rows start with YYYYMM; the annual section has 4-digit years
        if len(parts) >= 5 and len(parts[0]) == 6 and parts[0].isdigit():
            rows.append((parts[0], float(parts[4])))
    s = pd.Series({pd.Period(f"{ym[:4]}-{ym[4:]}", "M"): rf for ym, rf in rows}, name="RF")
    return s.sort_index()


def read_gsw(raw: Path = RAW) -> pd.DataFrame:
    """Svensson parameters of the Federal Reserve zero-coupon curve."""
    lines = (raw / "fed" / "feds200628.csv").read_text(encoding="utf-8-sig", errors="replace").splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("Date,"))
    df = pd.read_csv(io.StringIO("\n".join(lines[start:])), index_col=0, parse_dates=True)
    df = df[~df.index.isna()].sort_index()
    return df[["BETA0", "BETA1", "BETA2", "BETA3", "TAU1", "TAU2"]].astype(float)
