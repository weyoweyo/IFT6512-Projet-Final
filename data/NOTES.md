# Data notes

What a reader of the results should know about the data: the sources, how the series are prepared,
the extreme daily returns, and the known flaws. How to download and prepare the data: README, Section 4.

## Sources

| Data | Source | File under `data/raw/` |
|---|---|---|
| Prices, dividends, splits, volume of the 30 instruments, the two repair proxies (SPY, EWJ), the front-month oil and gas futures used by CARRY (CL=F, NG=F) and the VIX | Yahoo Finance via `yfinance` (`auto_adjust=False`, `actions=True`) | `yahoo/<ticker>.csv` (`ES=F` is `ES_F.csv`, `^VIX` is `VIX.csv`) |
| Monthly one-month bill rate (RF) | Kenneth French data library, `F-F_Research_Data_Factors_CSV.zip` | `french/` |
| Zero-coupon Treasury yields (Gürkaynak, Sack and Wright) | Federal Reserve, `feds200628.csv` | `fed/` |

The raw files are saved unchanged. `MANIFEST.json` holds, for each file, the source, the download
time (UTC) and the SHA-256 hash; for the Yahoo files also the ticker, the number of rows and the first
and last dates. The raw files are
not in git (Yahoo's terms do not allow redistribution). A new download does not give identical files:
Yahoo rewrites its adjusted closes after each dividend, and the French and Federal Reserve files
receive new rows and small revisions. `verify_manifest()` lists the files whose hash changed.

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
- A front futures price that is not positive (the crude oil front month on 20 April 2020) is
  ignored for the roll yield; the last positive price is used.

## Daily returns above 25% in absolute value

`scripts/01_panel.py` lists them; it shows only the rows up to the end of validation.

- **Up to 2019-12-31: none.** After the roll repair, no instrument has a daily excess return
  above 25% in absolute value in the burn-in or validation periods.
- **After 2019-12-31: three rows**, all in commodity funds. They are real market moves, not data errors,
  and were kept:

  | Day | Fund | Return | What happened |
  |---|---|---|---|
  | 2020-03-09 | USO | −25.3% | start of the oil price war between Saudi Arabia and Russia; US crude oil fell by 24.6% that day ([Wikipedia](https://en.wikipedia.org/wiki/2020_Russia%E2%80%93Saudi_Arabia_oil_price_war)) |
  | 2020-04-21 | USO | −25.1% | the day after the May contract of US crude oil settled below zero ([Bloomberg](https://www.bloomberg.com/news/articles/2020-04-22/what-an-oil-etf-has-to-do-with-plunging-oil-prices-quicktake)) |
  | 2026-01-30 | SLV | −28.6% | the largest one-day fall of the silver price on record ([Morningstar](https://global.morningstar.com/en-gb/markets/why-are-gold-silver-plunging)) |

  These rows were not examined before the test run, except that an early version of `01_panel.py` printed
  them once (see the test-period disclosure in `progress.md`). No design choice used them.

## Known flaws

They were found at the final review, after the test run. The settings and the code are frozen, so the data
were not changed; the effect of each flaw was measured instead.

- **Two contract changes were missed.** The repair replaces the returns of two fixed days per quarter. For the
  10- and 30-year Treasury futures, Yahoo's series changed contract on another day in December 2013 and in
  September 2015. The jump stayed in the data as a false loss:

  | Day | ZN (10 years) | ZB (30 years) |
  |---|---|---|
  | 2013-12-17 | −1.05% | −1.12% |
  | 2015-09-15 | −0.51% | −1.25% |

  With the books held on these days, this cost B2, SP and CC 2.2% to 2.5% of NAV over the validation period, B3
  0.7% and B1 0.2%; SP-CVaR and SP-MS gained 0.1% and 0.4%. The ranking by Sharpe ratio does not change; by net
  return, CC and B1 exchange places 2 and 3 (`scripts/93_report_numbers.py` recomputes these numbers). No missed
  change was found in 2020–2026.
- **The Bank of Japan rate stops in January 2025.** `boj_policy_rate.csv` ends with the rise to 0.50% and misses the
  later ones: 0.75% in December 2025, 1.0% in June 2026 and 1.25% in September 2026
  ([decision of 19 December 2025](https://www.boj.or.jp/en/mopo/mpmdeci/state_2025/k251219a.htm),
  [decision of 18 September 2026](https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2026/k260918a.pdf)). The rate enters
  only the CARRY score of the Nikkei future. With the right values, 6 of the last 45 weekly scores would change, and
  no forecast by more than 0.4 bp.
- **One doubtful price.** The 2-year Treasury future (ZT) falls by 0.23% on 28 December 2023, on a volume of 15
  contracts, the day before Yahoo's series changes contract. The 5-year future falls by 0.22% on the same day, and
  over 2023 the 2-year future moves 0.45 times as much as the 5-year one. So about 0.13% of the fall is out of line
  (twice the usual daily difference between the two futures, so it may also be a true price). B2, SP and CC then
  held 2.7 to 3.1 times the NAV in this future: the day may have cost them about 0.4% of NAV in the test, and B3 0.3%.
