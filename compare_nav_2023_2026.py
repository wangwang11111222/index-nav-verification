#!/usr/bin/env python3
"""
对比 513390（博时纳斯达克100ETF）和 161128（易方达标普信息科技LOF）
单位净值涨幅 + 按季度拆解。

依赖：pip install requests pandas lxml
运行：python compare_nav_2023_2026.py
"""

import requests
import pandas as pd
import time
import random
import re
from io import StringIO

START_DATE = "2023-05-01"
END_DATE   = "2026-06-23"

FUNDS = {
    "513390": "博时纳斯达克100ETF(QDII)",
    "161128": "易方达标普信息科技LOF(QDII)",
}

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")


def fetch_nav(code: str, start: str, end: str) -> pd.DataFrame | None:
    url = "https://fund.eastmoney.com/f10/F10DataApi.aspx"
    headers = {
        "User-Agent": UA,
        "Referer":    f"https://fundf10.eastmoney.com/jjjz_{code}.html",
        "Accept":     "*/*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Connection": "keep-alive",
    }
    all_rows, page, total_pages = [], 1, 1

    with requests.Session() as session:
        while page <= total_pages:
            params = {"type": "lsjz", "code": code, "page": page,
                      "sdate": start, "edate": end, "per": 49}
            try:
                for attempt in range(3):
                    try:
                        resp = session.get(url, params=params, headers=headers, timeout=15)
                        break
                    except (requests.ConnectionError, requests.Timeout):
                        if attempt < 2:
                            time.sleep(random.uniform(2.0, 4.0))
                        else:
                            raise
                resp.raise_for_status()
                text = resp.text

                if page == 1:
                    pm = re.search(r'pages:(\d+)', text)
                    rm = re.search(r'records:(\d+)', text)
                    total_pages   = int(pm.group(1)) if pm else 1
                    total_records = int(rm.group(1)) if rm else 0
                    if total_records == 0:
                        print(f"  [{code}] 无数据返回")
                        return None
                    print(f"  [{code}] 共 {total_records} 条，{total_pages} 页")

                cm = re.search(r'content:"(.*?)"', text)
                if not cm or "<td>" not in cm.group(1):
                    break

                dfs = pd.read_html(StringIO('<table>' + cm.group(1).split('<table>')[-1]))
                if not dfs or dfs[0].empty:
                    break

                raw = dfs[0]
                second_col = str(raw.columns[1]) if len(raw.columns) >= 2 else ""
                df = pd.DataFrame({"日期": raw.iloc[:, 0]})
                df["单位净值"] = pd.to_numeric(raw.iloc[:, 1], errors="coerce") \
                    if second_col == "单位净值" else pd.NA
                all_rows.append(df)

            except Exception as e:
                print(f"  [{code}] 第{page}页出错: {e}")
                break

            page += 1
            time.sleep(random.uniform(0.5, 1.2))

    if not all_rows:
        return None

    result = pd.concat(all_rows, ignore_index=True)
    result["日期"] = pd.to_datetime(
        result["日期"].astype(str).str.replace("*", "", regex=False).str.strip(),
        errors="coerce"
    )
    return (result.dropna(subset=["日期", "单位净值"])
                  .sort_values("日期")
                  .reset_index(drop=True))


def nav_at(df: pd.DataFrame, date_str: str) -> tuple:
    """返回不晚于 date_str 的最近一条 (日期字符串, NAV)"""
    sub = df[df["日期"] <= date_str]
    if sub.empty:
        return None, None
    row = sub.iloc[-1]
    return row["日期"].strftime("%Y-%m-%d"), row["单位净值"]


def compare_total(dfs: dict) -> None:
    print("\n" + "=" * 60)
    print(f"【总区间涨幅】{START_DATE} → {END_DATE}")
    print("=" * 60)
    summary = []
    for code, name in FUNDS.items():
        df = dfs.get(code)
        if df is None or df.empty:
            print(f"  {code} 无数据"); continue
        d0, n0 = df.iloc[0]["日期"].strftime("%Y-%m-%d"), df.iloc[0]["单位净值"]
        d1, n1 = df.iloc[-1]["日期"].strftime("%Y-%m-%d"), df.iloc[-1]["单位净值"]
        pct = (n1 - n0) / n0 * 100
        summary.append((code, name, d0, n0, d1, n1, pct))
        print(f"\n  {code}  {name}")
        print(f"    起始：{d0}  NAV = {n0:.4f}")
        print(f"    终止：{d1}  NAV = {n1:.4f}")
        print(f"    涨幅：{pct:+.2f}%")

    if len(summary) == 2:
        a, b = summary[0], summary[1]
        diff = a[6] - b[6]
        winner = a[1] if diff > 0 else b[1]
        print(f"\n  {a[0]}：{a[6]:+.2f}%  vs  {b[0]}：{b[6]:+.2f}%")
        print(f"  差距 {abs(diff):.2f}%  →  【{winner}】表现更好")
    print("=" * 60)


def compare_quarterly(dfs: dict) -> None:
    # 按季度末拆解，多加几个关键节点
    checkpoints = [
        "2023-06-30",
        "2023-09-30",
        "2023-12-31",
        "2024-03-31",
        "2024-06-30",
        "2024-09-30",
        "2024-12-31",
        "2025-03-31",
        "2025-06-30",
        "2025-09-30",
        "2025-12-31",
        "2026-06-23",
    ]

    print("\n" + "=" * 60)
    print("【按季度涨跌拆解】（NAV，单位净值）")
    print("=" * 60)

    for code, name in FUNDS.items():
        df = dfs.get(code)
        if df is None or df.empty:
            print(f"\n{code} 无数据"); continue
        print(f"\n{code}  {name}")
        print(f"  {'区间':<28} {'起始NAV':>8} {'终止NAV':>8} {'涨跌':>10}")
        print(f"  {'-'*58}")

        prev_date, prev_nav = None, None
        for cp in checkpoints:
            d, nav = nav_at(df, cp)
            if d is None:
                continue
            if prev_nav is not None:
                pct = (nav - prev_nav) / prev_nav * 100
                flag = "▲" if pct > 0 else "▼"
                label = f"{prev_date} → {d}"
                print(f"  {label:<28} {prev_nav:>8.4f} {nav:>8.4f} {flag}{pct:>+8.2f}%")
            prev_date, prev_nav = d, nav
    print("=" * 60)


def main():
    print(f"抓取日期范围：{START_DATE} ~ {END_DATE}")
    print(f"目标基金：{list(FUNDS.keys())}\n")

    dfs = {}
    for code, name in FUNDS.items():
        print(f"正在抓取 [{code}] {name} ...")
        df = fetch_nav(code, START_DATE, END_DATE)
        if df is not None and not df.empty:
            dfs[code] = df
            print(f"  成功，共 {len(df)} 条净值记录")
        else:
            print(f"  失败，无数据")
        time.sleep(random.uniform(1.0, 2.0))

    compare_total(dfs)
    compare_quarterly(dfs)


if __name__ == "__main__":
    main()
