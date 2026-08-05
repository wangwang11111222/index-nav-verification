"""
QDII基金实际股票仓位计算工具 v2
==============================
数据来源：天天基金网 fundf10.eastmoney.com
接口：FundArchivesDatas.aspx?type=zcpz  �? 资产配置（股�?债券/现金/其他�?
      FundArchivesDatas.aspx?type=jjcc  �? 持仓明细（联接基金穿透用�?

核心逻辑�?
- direct（直接持股型 ETF/LOF）：直接�?zcpz 里的"股票"占比
- feeder（场外联�?FOF）：�?jjcc 找持有的底层ETF比例，再乘以底层ETF自身股票占比

安装依赖：pip install akshare requests demjson3 beautifulsoup4 lxml pandas
"""

import time
import warnings
import re
import requests
import pandas as pd
from bs4 import BeautifulSoup
try:
    import demjson3 as demjson
except ImportError:
    import demjson

warnings.filterwarnings("ignore")

# ──────────────────────────────────────────────────────────────────────────────
# 基金清单
# ──────────────────────────────────────────────────────────────────────────────

FUND_LIST = [
    # ── 标普500 ───────────────────────────────────────────────────────────────
    {"code": "513500", "name": "博时标普500ETF",        "series": "标普500",     "type": "direct"},
    {"code": "159655", "name": "华夏标普ETF",            "series": "标普500",     "type": "direct"},
    {"code": "159612", "name": "国泰标普500ETF",         "series": "标普500",     "type": "direct"},
    {"code": "513650", "name": "南方标普500ETF",         "series": "标普500",     "type": "direct"},
    {"code": "161125", "name": "易方达标�?00LOF",       "series": "标普500",     "type": "direct"},

    # ── 纳斯达克100 ───────────────────────────────────────────────────────────
    {"code": "513100", "name": "国泰纳指ETF",            "series": "纳斯达克100", "type": "direct"},
    {"code": "513110", "name": "华泰柏瑞纳指100ETF",     "series": "纳斯达克100", "type": "direct"},
    {"code": "513300", "name": "华夏纳斯达克ETF",        "series": "纳斯达克100", "type": "direct"},
    {"code": "513390", "name": "博时纳指100ETF",         "series": "纳斯达克100", "type": "direct"},
    {"code": "159941", "name": "广发纳指ETF",            "series": "纳斯达克100", "type": "direct"},
    {"code": "159659", "name": "招商纳斯达克100ETF",     "series": "纳斯达克100", "type": "direct"},
    {"code": "159660", "name": "汇添富纳�?00ETF",       "series": "纳斯达克100", "type": "direct"},
    {"code": "159696", "name": "易方达纳指ETF",          "series": "纳斯达克100", "type": "direct"},
    {"code": "513870", "name": "富国纳指ETF",            "series": "纳斯达克100", "type": "direct"},
    {"code": "159632", "name": "华安纳斯达克ETF",        "series": "纳斯达克100", "type": "direct"},
    {"code": "161130", "name": "易方达纳斯达�?00LOF",   "series": "纳斯达克100", "type": "direct"},
    # 联接基金（穿透到底层ETF�?
    {"code": "270042", "name": "广发纳指100ETF联接A",   "series": "纳斯达克100", "type": "feeder", "underlying_etf": "159941"},
    {"code": "016055", "name": "博时纳指100联接A",       "series": "纳斯达克100", "type": "feeder", "underlying_etf": "513390"},

    # ── 标普信息科技 ──────────────────────────────────────────────────────────
    {"code": "161128", "name": "易方达标普信息科技LOF",  "series": "标普信息科技", "type": "direct"},

    # ── 纳指科技 ──────────────────────────────────────────────────────────────
    {"code": "159509", "name": "景顺长城纳指科技ETF",   "series": "纳指科技",    "type": "direct"},
]


# ──────────────────────────────────────────────────────────────────────────────
# 核心：抓取资产配置（股票仓位%�?
# ──────────────────────────────────────────────────────────────────────────────

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://fundf10.eastmoney.com/",
}


def fetch_zcpz(fund_code: str) -> pd.DataFrame:
    """
    抓取天天基金 zcpz（资产配置）接口�?
    返回 DataFrame，列：报告期 | 股票% | 债券% | 现金% | 其他%
    每行对应一个报告期（季度末/半年�?年末）�?
    """
    url = "https://fundf10.eastmoney.com/FundArchivesDatas.aspx"
    params = {"type": "zcpz", "code": fund_code, "rt": "0.12345"}
    try:
        r = requests.get(url, params=params, headers=HEADERS, timeout=15)
        r.raise_for_status()
        raw = r.text
        # 解析 JS 对象
        json_str = raw[raw.find("{"):-1] if "{" in raw else ""
        if not json_str:
            return pd.DataFrame()
        data = demjson.decode(json_str)
        html_content = data.get("content", "")
        if not html_content:
            return pd.DataFrame()

        soup = BeautifulSoup(html_content, "lxml")
        table = soup.find("table")
        if table is None:
            return pd.DataFrame()

        rows = table.find_all("tr")
        records = []
        for row in rows[1:]:  # 跳过表头
            cols = [td.get_text(strip=True) for td in row.find_all("td")]
            if len(cols) < 5:
                continue
            # 列顺序：报告�?| 股票 | 债券 | 现金 | 其他 | ...
            period = cols[0]
            def parse_pct(s):
                s = s.replace("%", "").replace("--", "0").strip()
                try:
                    return float(s)
                except:
                    return 0.0
            records.append({
                "报告�?:   period,
                "股票%":   parse_pct(cols[1]),
                "债券%":   parse_pct(cols[2]),
                "现金%":   parse_pct(cols[3]),
                "其他%":   parse_pct(cols[4]) if len(cols) > 4 else 0.0,
            })
        time.sleep(0.5)
        return pd.DataFrame(records)

    except Exception as e:
        print(f"    �?zcpz {fund_code} 失败: {e}")
        return pd.DataFrame()


def fetch_etf_hold_pct_in_feeder(feeder_code: str, etf_code: str, year: str) -> dict:
    """
    从联接基金的持仓明细（jjcc）里，找它持�?underlying ETF 的比例�?
    返回 {报告期字符串: 持有ETF占净�?}
    """
    import akshare as ak
    try:
        df = ak.fund_portfolio_hold_em(symbol=feeder_code, date=year)
        if df.empty:
            return {}
        result = {}
        for quarter, grp in df.groupby("季度"):
            # 在持仓里�?underlying ETF 代码
            etf_rows = grp[grp["股票代码"].astype(str).str.contains(etf_code, na=False)]
            if not etf_rows.empty:
                pct = etf_rows["占净值比�?].apply(
                    lambda x: float(str(x).replace("%", "")) if pd.notna(x) else 0.0
                ).sum()
            else:
                # 联接基金通常85-95%持ETF，若季报未单独披露则用全部股票仓位近�?
                pct = grp["占净值比�?].apply(
                    lambda x: float(str(x).replace("%", "")) if pd.notna(x) else 0.0
                ).sum()
            result[quarter] = pct
        time.sleep(0.5)
        return result
    except Exception as e:
        print(f"    �?feeder jjcc {feeder_code} 失败: {e}")
        return {}


def period_to_quarter_label(period: str) -> str:
    """�?'2024-03-31' 类日期转�?'2024Q1' 这样的标�?""
    m = re.search(r'(\d{4})[-年](\d{1,2})', period)
    if not m:
        return period
    y, mo = m.group(1), int(m.group(2))
    q = (mo - 1) // 3 + 1
    return f"{y}Q{q}"


# ──────────────────────────────────────────────────────────────────────────────
# 主流�?
# ──────────────────────────────────────────────────────────────────────────────

def main(year: str = "2024"):
    print(f"\n{'='*65}")
    print(f"  QDII基金实际股票仓位（资产配置口径） | 年份: {year}")
    print(f"{'='*65}\n")

    # 缓存底层ETF的zcpz数据
    etf_zcpz_cache = {}
    records = []

    for fund in FUND_LIST:
        code   = fund["code"]
        name   = fund["name"]
        series = fund["series"]
        ftype  = fund["type"]

        print(f"  [{ftype}] {code} {name}")

        if ftype == "direct":
            df = fetch_zcpz(code)
            if df.empty:
                print(f"    �?无数�?)
                continue
            # 过滤本年数据
            df_year = df[df["报告�?].str.contains(year, na=False)]
            if df_year.empty:
                df_year = df.head(4)  # fallback 取最�?�?
            for _, row in df_year.iterrows():
                records.append({
                    "系列":      series,
                    "基金代码":  code,
                    "基金名称":  name,
                    "类型":      ftype,
                    "报告�?:    row["报告�?],
                    "季度标签":  period_to_quarter_label(row["报告�?]),
                    "股票仓位%": row["股票%"],
                    "现金%":     row["现金%"],
                    "其他%":     row["其他%"],
                })

        else:  # feeder：穿透计�?
            underlying = fund.get("underlying_etf", "")

            # 获取底层ETF的zcpz
            if underlying not in etf_zcpz_cache:
                print(f"    �?拉底层ETF {underlying} zcpz...")
                etf_zcpz_cache[underlying] = fetch_zcpz(underlying)
            etf_df = etf_zcpz_cache[underlying]

            if etf_df.empty:
                print(f"    �?底层ETF {underlying} 无数据，跳过")
                continue

            # feeder自身zcpz（持有ETF的比例在"股票%"列体现，因ETF被算�?股票"�?
            feeder_df = fetch_zcpz(code)

            # 同时�?jjcc 明细，精确获取持有ETF的比�?
            etf_hold_pcts = fetch_etf_hold_pct_in_feeder(code, underlying, year)

            # 对每个报告期做穿�?
            etf_year_df = etf_df[etf_df["报告�?].str.contains(year, na=False)]
            if etf_year_df.empty:
                etf_year_df = etf_df.head(4)

            for _, etf_row in etf_year_df.iterrows():
                period = etf_row["报告�?]
                etf_stock_pct = etf_row["股票%"]  # 底层ETF自身股票仓位

                # 找联接基金在该期持有该ETF的比�?
                ql = period_to_quarter_label(period)
                hold_pct = None
                for k, v in etf_hold_pcts.items():
                    if ql in period_to_quarter_label(k) or k[:6] in period:
                        hold_pct = v
                        break
                if hold_pct is None:
                    # 用feeder自身zcpz里的"股票%"作为持有ETF比例
                    if not feeder_df.empty:
                        feeder_row = feeder_df[feeder_df["报告�?].str.contains(period[:7], na=False)]
                        hold_pct = feeder_row["股票%"].iloc[0] if not feeder_row.empty else 90.0
                    else:
                        hold_pct = 90.0  # 联接基金典型�?

                actual_stock_pct = round(hold_pct * etf_stock_pct / 100, 2)
                records.append({
                    "系列":      series,
                    "基金代码":  code,
                    "基金名称":  name,
                    "类型":      f"feeder→{underlying}",
                    "报告�?:    period,
                    "季度标签":  ql,
                    "股票仓位%": actual_stock_pct,
                    "现金%":     None,
                    "其他%":     None,
                    "_ETF股票%": etf_stock_pct,
                    "_持ETF%":   hold_pct,
                })

    if not records:
        print("�?未获取到任何数据")
        return

    df_all = pd.DataFrame(records)

    # ── 打印结果 ──────────────────────────────────────────────────────────────
    print(f"\n{'='*65}")
    print("  各基金季度股票实际仓位（资产配置口径，含现金拖累�?)
    print(f"{'='*65}")

    for series, grp in df_all.groupby("系列"):
        print(f"\n【{series}�?)
        pivot = grp.pivot_table(
            index=["基金代码", "基金名称"],
            columns="季度标签",
            values="股票仓位%",
            aggfunc="first",
        )
        print(pivot.to_string())

    # ── 平均�?────────────────────────────────────────────────────────────────
    print(f"\n{'='*65}")
    print("  各系列平均股票仓�?（等权）")
    print(f"{'='*65}")
    avg = df_all.groupby(["系列", "季度标签"])["股票仓位%"].mean().round(2)
    print(avg.unstack().to_string())

    # ── 现金拖累 ──────────────────────────────────────────────────────────────
    print(f"\n{'='*65}")
    print("  各基金平均现金拖累（100% - 股票仓位%�?)
    print(f"{'='*65}")
    drag = df_all.copy()
    drag["现金拖累%"] = 100.0 - drag["股票仓位%"]
    drag_avg = drag.groupby(["系列", "基金代码", "基金名称"])["现金拖累%"].mean().round(2)
    print(drag_avg.to_string())

    # ── 导出 ──────────────────────────────────────────────────────────────────
    out_path = f"qdii_stock_ratios_v2_{year}.csv"
    df_all.to_csv(out_path, index=False, encoding="utf-8-sig")
    print(f"\n�?已保�? {out_path}")

    return df_all


if __name__ == "__main__":
    result = main(year="2026")