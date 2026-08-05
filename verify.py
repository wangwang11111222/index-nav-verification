# pip install pandas numpy requests matplotlib

import pandas as pd
import numpy as np
import requests
import matplotlib.pyplot as plt
from urllib.parse import quote

# ========= 你主要改这里 =========
START = "2016-12-13"
END = "2025-12-31"

# Yahoo Finance 上的 S&P 500 Information Technology
INDEX_TICKER = "^SP500-45"

# 年报披露的“自基金合同生效起至今”业绩比较基准收益率�?56.24%
REPORTED_BENCHMARK_RETURN = 5.5624

# 活期存款利率（税后），年化。基准里只占 5%，影响很小�?
# 如果你认为基金用的是商业银行挂牌活期而非央行基准，可在这里加日期变更�?
DEMAND_DEPOSIT_RATE_SCHEDULE = {
    "2015-10-24": 0.0035,  # 0.35%
    # 例如要测试银行挂牌利率变化，可自行打开�?
    # "2022-09-15": 0.0025,
    # "2023-09-01": 0.0020,
    # "2024-07-25": 0.0015,
}
# =================================


def to_unix(date_str: str) -> int:
    return int(pd.Timestamp(date_str, tz="UTC").timestamp())


def fetch_yahoo_close(ticker: str, start: str, end: str) -> pd.Series:
    """
    直接调用 Yahoo Finance chart API，取 daily close�?
    注意：end �?Yahoo API 里是排他的，所以这里自�?+1 天�?
    """
    start_ts = to_unix(start)
    end_exclusive = (pd.Timestamp(end) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    end_ts = to_unix(end_exclusive)

    symbol = quote(ticker, safe="")
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    params = {
        "period1": start_ts,
        "period2": end_ts,
        "interval": "1d",
        "events": "history",
        "includeAdjustedClose": "true",
    }
    headers = {"User-Agent": "Mozilla/5.0"}

    r = requests.get(url, params=params, headers=headers, timeout=20)
    r.raise_for_status()
    js = r.json()

    result = js["chart"]["result"][0]
    ts = pd.to_datetime(result["timestamp"], unit="s", utc=True)
    dates = ts.tz_convert("America/New_York").normalize().tz_localize(None)

    q = result["indicators"]["quote"][0]
    close = pd.Series(q["close"], index=dates, name="index_usd_close")
    close = close.dropna()
    close = close[~close.index.duplicated(keep="last")]
    return close


def fetch_fred_series(series_id: str, start: str, end: str) -> pd.Series:
    """
    FRED �?key CSV 接口�?
    DEXCHUS = CNY per USD，即 1 美元兑多少人民币�?
    """
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    df = pd.read_csv(url)
    df = df.rename(columns={"observation_date": "date", series_id: "value"})
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"].replace(".", np.nan), errors="coerce")
    s = df.set_index("date")["value"].sort_index().dropna()
    return s.loc[start:end].rename(series_id)


def build_cash_daily_rate(index_dates: pd.DatetimeIndex, schedule: dict) -> pd.Series:
    schedule_s = pd.Series(
        {pd.Timestamp(k): float(v) for k, v in schedule.items()}
    ).sort_index()

    rates = []
    for d in index_dates:
        valid = schedule_s.loc[schedule_s.index <= d]
        if valid.empty:
            raise ValueError(f"利率表没有覆盖到 {d.date()}，请补一个更早的利率�?)
        rates.append(valid.iloc[-1])

    annual = pd.Series(rates, index=index_dates, name="cash_annual_rate_after_tax")
    daily = (1 + annual) ** (1 / 365.0) - 1
    daily.name = "cash_daily_return"
    return daily


# 1) 抓取指数美元价格
idx_usd = fetch_yahoo_close(INDEX_TICKER, START, END)

# 2) 抓取 USD/CNY，并对齐到美股交易日
usd_cny_raw = fetch_fred_series("DEXCHUS", START, END)
usd_cny = usd_cny_raw.reindex(idx_usd.index, method="ffill").bfill()
usd_cny.name = "usd_cny"

# 3) 折成人民币计价指�?
df = pd.concat([idx_usd, usd_cny], axis=1).dropna()
df["index_cny"] = df["index_usd_close"] * df["usd_cny"]

# 4) 计算每日收益
df["index_usd_ret"] = df["index_usd_close"].pct_change()
df["fx_ret"] = df["usd_cny"].pct_change()
df["index_cny_ret"] = df["index_cny"].pct_change()

cash_daily = build_cash_daily_rate(df.index, DEMAND_DEPOSIT_RATE_SCHEDULE)

# 5) 按基金业绩比较基准的常见口径：每日复�?
# 基准日收�?= 95% * 人民币计价指数日收益 + 5% * 活期存款日收�?
bench_daily = 0.95 * df["index_cny_ret"].fillna(0) + 0.05 * cash_daily
df["benchmark_nav_calc"] = (1 + bench_daily).cumprod()
df["benchmark_ret_calc"] = df["benchmark_nav_calc"] - 1

# 6) 额外输出几个 sanity check
index_usd_return = df["index_usd_close"].iloc[-1] / df["index_usd_close"].iloc[0] - 1
fx_return = df["usd_cny"].iloc[-1] / df["usd_cny"].iloc[0] - 1
index_cny_return = df["index_cny"].iloc[-1] / df["index_cny"].iloc[0] - 1
cash_return = (1 + cash_daily).prod() - 1
benchmark_return = df["benchmark_ret_calc"].iloc[-1]

print("======== 区间 ========")
print(f"start: {df.index[0].date()}  end: {df.index[-1].date()}  trading_days: {len(df)}")

print("\n======== 原始数据起止 ========")
print(f"指数美元�? {df['index_usd_close'].iloc[0]:.4f} -> {df['index_usd_close'].iloc[-1]:.4f}")
print(f"USD/CNY:    {df['usd_cny'].iloc[0]:.4f} -> {df['usd_cny'].iloc[-1]:.4f}")
print(f"指数人民�? {df['index_cny'].iloc[0]:.4f} -> {df['index_cny'].iloc[-1]:.4f}")

print("\n======== 收益拆解 ========")
print(f"指数美元价格收益:        {index_usd_return:.2%}")
print(f"汇率收益 USD/CNY:         {fx_return:.2%}")
print(f"指数折人民币后收�?      {index_cny_return:.2%}")
print(f"活期存款复利收益:        {cash_return:.2%}")
print(f"复算业绩比较基准收益:    {benchmark_return:.2%}")

print("\n======== 与年�?556.24% 对比 ========")
print(f"年报披露基准收益:        {REPORTED_BENCHMARK_RETURN:.2%}")
print(f"复算 - 年报:             {(benchmark_return - REPORTED_BENCHMARK_RETURN):.2%}")

# 7) 画图
plt.figure(figsize=(10, 5))
df["benchmark_nav_calc"].plot(label="Calculated benchmark NAV")
(df["index_cny"] / df["index_cny"].iloc[0]).plot(label="S&P 500 IT price index in CNY")
plt.title("Benchmark replication check")
plt.ylabel("Growth of 1")
plt.legend()
plt.grid(True)
plt.show()