# Data notes

Spec 01 asks that every daily return above 25% in absolute value is explained here,
together with anything else about the data that a reader of the results should know.

## Sources

| Data | Source | File under `data/raw/` |
|---|---|---|
| Prices, dividends, splits, volume of the 30 instruments, the repair proxies and VIX | Yahoo Finance via `yfinance` (`auto_adjust=False`, `actions=True`) | `yahoo/<ticker>.csv` |
| Monthly one-month bill rate (RF) | Kenneth French data library, `F-F_Research_Data_Factors_CSV.zip` | `french/` |
| Zero-coupon Treasury yields (Gürkaynak, Sack and Wright) | Federal Reserve, `feds200628.csv` | `fed/` |

The raw files are saved unchanged. `MANIFEST.json` holds, for each file, the source, the download
time (UTC), the number of rows, the first and last dates and the SHA-256 hash. The raw files are
not in git (Yahoo's terms do not allow redistribution); a new download gives the same rows, but
Yahoo rewrites adjusted closes after dividends, so the hashes of the Yahoo files will differ.
`verify_manifest()` lists the files whose hash changed.

`data/static/` holds three small hand-written tables: futures contract terms
(`futures.csv`), ETF costs (`etf_costs.csv`) and the Bank of Japan policy rate
(`boj_policy_rate.csv`). Some of their values were typed from memory and are flagged as
unverified in `memory.md` §7.

## Processing (spec 01)

- ETF excess return: adjusted-close return minus the daily bill rate
  `rf_d = (1 + RF_m)^(1/N_m) - 1`, with `N_m` the trading days of month `m` (D2). The French
  daily file is rounded to 0.01% a day and is not used.
- Futures excess return: close-to-close change. Yahoo's continuous series jump at each quarterly
  roll; the anchor day and the next trading day are replaced by beta times a proxy return (D1).
  Anchor days: ES the third Friday; NKD the second Friday; ZT and ZF the last business day of the
  month; ZN and ZB seven business days before it.
- The Treasury futures carry uses the zero-coupon curve of the GSW file at the date five days
  before the decision.
- A front futures price that is not positive (for example the crude oil front month on a single
  day) is ignored for the roll yield; the last positive price is used.

## Daily returns above 25% in absolute value

`scripts/01_panel.py` lists them; it shows only the rows up to the end of validation.

- **Up to 2019-12-31: none.** After the roll repair, no instrument has a daily excess return
  above 25% in absolute value in the burn-in or validation periods.
- **After 2019-12-31: three rows**, counted but not examined, because the test period is not
  looked at before the single test run (spec 15). They will be explained here after that run.
  An earlier version of the script printed these three rows once, before the output was
  restricted; see the test-period disclosure in `progress.md`. No design choice used them.
