# Index NAV Verification

A small toolkit of independent scripts for fund due diligence: reconstructing a fund's
stated benchmark from public index and FX data, comparing NAV growth between funds,
and computing the look-through equity exposure of QDII funds that invest through
feeder structures.

## Key Features

- **Benchmark reconstruction** — rebuilds the "95% index (CNY-converted) + 5% deposit
  rate" benchmark of E Fund S&P 500 Information Technology LOF (161128) from daily
  index and USD/CNY series, and charts it against the reported cumulative return.
- **Lightweight cross-check** — a second, dependency-light implementation of the same
  benchmark using the Yahoo Finance chart API and a FRED series for the cash leg.
- **NAV comparison** — scrapes paginated daily NAV tables from Eastmoney and compares
  total and quarterly growth between two funds.
- **Asset-allocation scraping** — pulls fund asset-allocation (zcpz) tables and the
  percentage of an ETF held inside a feeder fund, labelled by reporting quarter.
- **QDII look-through exposure** — combines direct stock allocation and feeder-fund
  holdings to estimate each fund's actual equity exposure and writes it to CSV.

## Directory Structure

```
index-nav-verification/
├── benchmark_verify_161128.py      # Benchmark reconstruction for fund 161128 (yfinance + matplotlib)
├── verify.py                       # Lightweight benchmark check (Yahoo chart API + FRED)
├── compare_nav_2023_2026.py        # NAV comparison with quarterly breakdown (Eastmoney)
├── checkboshi_yifangda.py          # Asset allocation + feeder ETF holding scraper
├── qdii_stock_ratio.py             # QDII look-through equity exposure calculator
├── benchmark_161128.png            # Committed sample chart
├── benchmark_161128_data.csv       # Committed sample benchmark data
├── qdii_stock_ratios_20260710.csv  # Committed sample exposure results
├── requirements.txt
├── LICENSE
├── .gitignore
└── README.md
```

## Installation

```bash
pip install -r requirements.txt
```

Python 3.10+ is recommended. All scripts pull data from public web endpoints and
therefore need network access.

## Usage

Each script is standalone and takes no command-line arguments:

```bash
# Reconstruct and chart the benchmark for fund 161128
python benchmark_verify_161128.py

# Lightweight benchmark cross-check
python verify.py

# Compare NAV growth between two funds, with quarterly breakdown
python compare_nav_2023_2026.py

# Scrape asset allocation and feeder ETF holdings
python checkboshi_yifangda.py

# Compute QDII look-through equity exposure
python qdii_stock_ratio.py
```

## Method Summary

| Step | Formula |
|------|---------|
| CNY-converted index return | `R_cny(t) = [I(t) × FX(t)] / [I(t-1) × FX(t-1)] - 1` |
| Benchmark return | `B(t) = R_cny(t) × 0.95 + R_deposit_daily(t) × 0.05` |
| After-tax deposit rate | `R_after_tax = R_pretax × (1 - 0.20)` |
| Feeder look-through | `Equity% = feeder_holding% × underlying_ETF_equity%` |

## Dependencies

From `requirements.txt`: `yfinance`, `pandas`, `numpy`, `requests`, `matplotlib`,
`beautifulsoup4`, `lxml`, `demjson3`.

## Status

Several scripts in this repository have file-encoding corruption that was committed to
git history — Chinese comments and strings contain invalid UTF-8 byte sequences, and in
places the damage extends into string literals and bracketed expressions. Current state:

| File | Parses today | Reported error |
|------|--------------|----------------|
| `verify.py` | yes | — |
| `benchmark_verify_161128.py` | no | `SyntaxError: (unicode error) 'utf-8' codec can't decode bytes` |
| `compare_nav_2023_2026.py` | no | `SyntaxError: (unicode error) 'utf-8' codec can't decode bytes` |
| `checkboshi_yifangda.py` | no | `SyntaxError: unterminated string literal` |
| `qdii_stock_ratio.py` | no | `SyntaxError: closing parenthesis '}' does not match opening parenthesis '['` |

Some repairs have already been made, but the remaining damage cannot be recovered from
the committed bytes alone; those files need to be re-exported from clean UTF-8
originals before they will run. The structure and behaviour described above are taken
from the readable parts of the sources.

## Notes

- The committed CSV and PNG files are sample outputs from earlier runs, kept for
  reference; re-running the scripts will produce fresh data.
- The scripts scrape public web pages whose markup and endpoints can change without
  notice; scraping logic may need updating over time.
- Research/verification tooling only; nothing here is investment advice.

## License

Released under the [MIT License](LICENSE).
