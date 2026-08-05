# Index NAV Verification

A toolkit for validating ETF and fund NAV behavior against benchmark replications, comparing fund performance across providers, and calculating QDII fund actual equity exposure through feeder-fund look-through.

## Overview

This project provides four independent verification modules for investment research:

1. **Benchmark Replication** �?Reconstructs a fund's reported benchmark (95% index + 5% deposit rate) from raw data and compares against the fund's reported cumulative return
2. **NAV Comparison** �?Scrapes daily NAV from Eastmoney and compares returns across QDII funds with quarterly breakdowns
3. **NAV Trajectory Check** �?Validates NAV growth patterns for specific fund pairs
4. **QDII Stock Ratio Calculator** �?Computes actual equity exposure by looking through feeder funds to underlying ETFs

## Scripts

### `benchmark_verify_161128.py`
Reconstructs the benchmark for E Fund S&P 500 IT Index LOF (161128):

```
benchmark_return(t) = index_return_cny(t) × 0.95 + daily_deposit_rate × 0.05
```

- **Data sources**: Yahoo Finance API (`^SP500-45`, `USDCNY=X`), PBOC deposit rate schedule
- **Method**: Daily currency-converted index returns × 95% + after-tax deposit rate × 5%
- **Output**: Cumulative return comparison chart and CSV (`benchmark_161128.png`, `benchmark_161128_data.csv`)

### `verify.py`
Lightweight benchmark checker using Yahoo Finance chart API:

- Fetches daily close for `^SP500-45` and `USDCNY=X`
- Computes 95% index + 5% demand deposit benchmark
- Compares against reported 556.24% benchmark return

### `compare_nav_2023_2026.py`
Compares NAV growth between Bosera NASDAQ 100 ETF (513390) and E Fund S&P IT LOF (161128):

- **Data source**: Eastmoney `F10DataApi.aspx` (paginated HTML scraping)
- **Output**: Quarterly return breakdown, cumulative growth comparison

### `checkboshi_yifangda.py`
Validates NAV trajectories for specific fund pairs with growth rate analysis.

### `qdii_stock_ratio.py`
Calculates actual equity exposure for QDII funds, handling both direct-holding and feeder-fund structures:

- **Direct funds** (ETF/LOF holding stocks directly): Reads stock allocation percentage from asset config page
- **Feeder funds** (FOF/feeder holding underlying ETFs): Looks through to underlying ETF, multiplies allocation
- **Auto-detection**: Identifies feeder funds by zero stock allocation + fund investment gap
- **Data source**: Eastmoney `fundf10.eastmoney.com` (asset config + holdings)
- **Output**: `qdii_stock_ratios_20260710.csv` �?equity exposure by fund and series

## Project Structure

```
index-nav-verification/
├── benchmark_verify_161128.py     # Full benchmark reconstruction (yfinance)
├── verify.py                      # Lightweight benchmark check (requests)
├── compare_nav_2023_2026.py       # NAV comparison with quarterly breakdown
├── checkboshi_yifangda.py         # Fund pair NAV trajectory validation
├── qdii_stock_ratio.py            # QDII equity exposure look-through
├── benchmark_161128.png           # Benchmark replication chart
├── benchmark_161128_data.csv      # Benchmark daily data
├── qdii_stock_ratios_20260710.csv # QDII exposure results
├── .gitignore
└── README.md
```

## Tech Stack

- **Python 3.10+**
- **Data sources**: Yahoo Finance API, FRED API, Eastmoney (web scraping)
- **Libraries**: yfinance, pandas, numpy, requests, matplotlib, beautifulsoup4, lxml

## Installation

```bash
git clone https://github.com/wangwang11112222/index-nav-verification.git
cd index-nav-verification
pip install -r requirements.txt
```

## Usage

```bash
# Reconstruct benchmark for fund 161128
python benchmark_verify_161128.py

# Lightweight benchmark verification
python verify.py

# Compare NAV between two QDII funds
python compare_nav_2023_2026.py

# Calculate QDII actual equity exposure
python qdii_stock_ratio.py
```

## Key Methods

| Method | Description |
|--------|-------------|
| Currency-converted index return | `R_cny(t) = [I(t) × FX(t)] / [I(t-1) × FX(t-1)] - 1` |
| Benchmark formula | `B(t) = R_index_cny(t) × 0.95 + R_deposit_daily(t) × 0.05` |
| Feeder look-through | `Equity% = Fund_holding% × Underlying_ETF_equity%` |
| After-tax deposit rate | `R_after_tax = R_pretax × (1 - 0.20)` |

## License

MIT
