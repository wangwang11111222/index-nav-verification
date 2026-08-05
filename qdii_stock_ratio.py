"""
QDII基金实际股票仓位计算工具 v4
==============================
数据来源：天天基金网 fundf10.eastmoney.com/zcpz_{code}.html
自动识别桥接基金的底层ETF，自动穿透计算实际股票仓位�?
逻辑�?- direct基金：股票仓�?= zcpz股票%
- feeder基金�?    持ETF% = 100 - 现金% - 债券%（缺口即基金投资部分�?    实际股票% = 持ETF% × 底层ETF股票%
    拖累% = 现金% + 债券% + 持ETF% × (底层ETF现金% + 底层ETF债券%)
- 判断是否feeder：zcpz股票%�?且有基金投资缺口

底层ETF自动识别：从天天基金基本概况页面抓取"投资标的"ETF代码

安装：pip install requests beautifulsoup4 lxml pandas
"""

import re
import time
import requests
import pandas as pd
from bs4 import BeautifulSoup
from datetime import date

# ──────────────────────────────────────────────────────────────────────────────
# 基金清单（只需要填代码、名称、系列，底层ETF自动识别�?# type="auto" 表示自动判断是direct还是feeder
# ──────────────────────────────────────────────────────────────────────────────

FUND_LIST = [
    # ════════════════════════════════════════════════════════
    # 标普500系列
    # ════════════════════════════════════════════════════════
    # 场内ETF（直接持股）
    {"code": "513500", "name": "博时标普500ETF",         "series": "标普500"},
    {"code": "159655", "name": "华夏标普ETF",             "series": "标普500"},
    {"code": "159612", "name": "国泰标普500ETF",          "series": "标普500"},
    {"code": "513650", "name": "南方标普500ETF",          "series": "标普500"},
    # 场外LOF（直接持股）
    {"code": "161125", "name": "易方达标�?00LOF",        "series": "标普500"},
    # 场外联接（feeder→底层ETF�?    {"code": "050025", "name": "博时标普500ETF联接A",     "series": "标普500",
     "underlying_etf": "513500"},   # �?博时标普500ETF
    {"code": "013425", "name": "博时标普500ETF联接美元A", "series": "标普500",
     "underlying_etf": "513500"},   # �?博时标普500ETF
    {"code": "018064", "name": "华夏标普500ETF联接A",     "series": "标普500",
     "underlying_etf": "159655"},   # �?华夏标普ETF
    {"code": "017028", "name": "国泰标普500ETF联接A",     "series": "标普500",
     "underlying_etf": "159612"},   # �?国泰标普500ETF

    # ════════════════════════════════════════════════════════
    # 纳斯达克100系列
    # ════════════════════════════════════════════════════════
    # 场内ETF（直接持股）
    {"code": "513100", "name": "国泰纳指ETF",             "series": "纳斯达克100"},
    {"code": "513110", "name": "华泰柏瑞纳指100ETF",      "series": "纳斯达克100"},
    {"code": "513300", "name": "华夏纳斯达克ETF",         "series": "纳斯达克100"},
    {"code": "513390", "name": "博时纳指100ETF",          "series": "纳斯达克100"},
    {"code": "159941", "name": "广发纳指ETF",             "series": "纳斯达克100"},
    {"code": "159659", "name": "招商纳斯达克100ETF",      "series": "纳斯达克100"},
    {"code": "159660", "name": "汇添富纳�?00ETF",        "series": "纳斯达克100"},
    {"code": "159696", "name": "易方达纳指ETF",           "series": "纳斯达克100"},
    {"code": "513870", "name": "富国纳指ETF",             "series": "纳斯达克100"},
    {"code": "159632", "name": "华安纳斯达克ETF",         "series": "纳斯达克100"},
    {"code": "159501", "name": "嘉实纳指ETF",             "series": "纳斯达克100"},
    {"code": "159513", "name": "大成纳斯达克100ETF",      "series": "纳斯达克100"},
    # 场外指数（直接持股，非联接）
    {"code": "016452", "name": "南方纳斯达克100指数A",    "series": "纳斯达克100"},
    {"code": "019172", "name": "摩根纳斯达克100指数A",    "series": "纳斯达克100"},
    {"code": "019441", "name": "万家纳斯达克100指数A",    "series": "纳斯达克100"},
    # 场外联接/LOF桥接（feeder→底层ETF�?    {"code": "161130", "name": "易方达纳斯达�?00LOF",      "series": "纳斯达克100",
     "underlying_etf": "159696"},   # �?易方达纳指ETF
    {"code": "270042", "name": "广发纳指100ETF联接A",       "series": "纳斯达克100",
     "underlying_etf": "159941"},   # �?广发纳指ETF
    {"code": "016055", "name": "博时纳指100联接A",          "series": "纳斯达克100",
     "underlying_etf": "513390"},   # �?博时纳指100ETF
    {"code": "016532", "name": "嘉实纳指100ETF联接A",       "series": "纳斯达克100",
     "underlying_etf": "159501"},   # �?嘉实纳指ETF
    {"code": "000834", "name": "大成纳斯达克100ETF联接A",   "series": "纳斯达克100",
     "underlying_etf": "159513"},   # �?大成纳斯达克100ETF
    {"code": "019547", "name": "招商纳斯达克100ETF联接A",   "series": "纳斯达克100",
     "underlying_etf": "159659"},   # �?招商纳斯达克100ETF
    {"code": "019524", "name": "华泰柏瑞纳指100ETF联接A",   "series": "纳斯达克100",
     "underlying_etf": "513110"},   # �?华泰柏瑞纳指100ETF
    {"code": "015299", "name": "华夏纳斯达克100ETF联接A",   "series": "纳斯达克100",
     "underlying_etf": "513300"},   # �?华夏纳斯达克ETF
    {"code": "018966", "name": "汇添富纳�?00ETF联接A",     "series": "纳斯达克100",
     "underlying_etf": "159660"},   # �?汇添富纳�?00ETF
    {"code": "040046", "name": "华安纳斯达克100ETF联接A",   "series": "纳斯达克100",
     "underlying_etf": "159632"},   # �?华安纳斯达克ETF

    # ════════════════════════════════════════════════════════
    # 标普信息科技系列
    # ════════════════════════════════════════════════════════
    {"code": "161128", "name": "易方达标普信息科技LOF",   "series": "标普信息科技"},

    # ════════════════════════════════════════════════════════
    # 纳指科技系列
    # ════════════════════════════════════════════════════════
    {"code": "159509", "name": "景顺长城纳指科技ETF",     "series": "纳指科技"},
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Referer": "https://fund.eastmoney.com/",
    "Accept-Language": "zh-CN,zh;q=0.9",
}

def fetch_zcpz(fund_code: str) -> pd.DataFrame:
    """
    抓取 zcpz 资产配置页面�?    列：报告�?| 股票% | 债券% | 现金% | 净资产(�?
    """
    url = f"https://fundf10.eastmoney.com/zcpz_{fund_code}.html"
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        r.raise_for_status()
        r.encoding = "utf-8"
        soup = BeautifulSoup(r.text, "lxml")

        table = soup.find("table", attrs={"class": lambda c: c and "tzxq" in c})
        if table is None:
            for t in soup.find_all("table"):
                if "股票" in t.get_text():
                    table = t
                    break
        if table is None:
            return pd.DataFrame()

        def p(s):
            s = str(s).replace("%", "").strip()
            if re.match(r'^-+$', s) or s == "":
                return 0.0
            try:
                return float(s)
            except:
                return 0.0

        records = []
        for row in table.find_all("tr")[1:]:
            cols = [td.get_text(strip=True) for td in row.find_all("td")]
            if len(cols) < 4:
                continue
            records.append({
                "报告�?:     cols[0],
                "股票%":     p(cols[1]),
                "债券%":     p(cols[2]),
                "现金%":     p(cols[3]),
                "净资产(�?": p(cols[-1]),
            })

        time.sleep(0.5)
        return pd.DataFrame(records)

    except Exception as e:
        print(f"    �?zcpz {fund_code}: {e}")
        return pd.DataFrame()


def period_label(period: str) -> str:
    m = re.search(r'(\d{4})[-年](\d{1,2})', str(period))
    if not m:
        return str(period)
    y, mo = m.group(1), int(m.group(2))
    return f"{y}Q{(mo-1)//3+1}"


# ──────────────────────────────────────────────────────────────────────────────
# 主流�?# ──────────────────────────────────────────────────────────────────────────────

def main(n_periods: int = 4):
    print(f"\n{'='*65}")
    print(f"  QDII基金股票实际仓位 | 自动识别桥接基金+穿透计�?)
    print(f"  最�?{n_periods} 期报�?)
    print(f"{'='*65}\n")

    # Step1: 先确定哪些是feeder，收集所有需要拉取的代码（含底层ETF�?    all_codes = set(f["code"] for f in FUND_LIST)
    etf_map   = {}  # feeder_code �?underlying_etf_code
    fund_types = {}

    for fund in FUND_LIST:
        code = fund["code"]
        if "underlying_etf" in fund:
            fund_types[code] = "feeder"
            etf_map[code]    = fund["underlying_etf"]
            all_codes.add(fund["underlying_etf"])
        else:
            fund_types[code] = "direct"

    # Step2: 拉取所有基金zcpz
    raw_data = {}
    for code in sorted(all_codes):
        name = next((f["name"] for f in FUND_LIST if f["code"] == code), code)
        ftype = fund_types.get(code, "direct")
        print(f"  [{ftype}] {code} {name}")
        df = fetch_zcpz(code)
        raw_data[code] = df
        if df.empty:
            print(f"    �?无数�?)
        else:
            r = df.iloc[0]
            print(f"    �?{len(df)}�?| 最�?{r['报告�?]} 股票{r['股票%']}% 债券{r['债券%']}% 现金{r['现金%']}%")

    # Step2: 计算实际仓位
    print(f"\n{'='*65}\n  计算实际仓位...\n{'='*65}")

    records = []
    for fund in FUND_LIST:
        code   = fund["code"]
        series = fund["series"]
        name   = fund["name"]
        ftype  = fund_types.get(code, "direct")
        df     = raw_data.get(code, pd.DataFrame())

        if df.empty or ftype == "unknown":
            continue

        for _, row in df.head(n_periods).iterrows():
            period   = row["报告�?]
            ql       = period_label(period)
            stock_pct_raw = row["股票%"]
            bond_pct      = row["债券%"]
            cash_pct      = row["现金%"]

            if ftype == "direct":
                # 股票仓位 = 100 - 现金 - 债券（期�?其他归入股票侧）
                stock_pct = round(100 - cash_pct - bond_pct, 2)
                drag_pct  = round(cash_pct + bond_pct, 2)

            else:  # feeder
                etf_code      = etf_map.get(code, "")
                feeder_etf_pct = round(100 - cash_pct - bond_pct, 2)  # 持ETF% = 缺口

                etf_df  = raw_data.get(etf_code, pd.DataFrame())
                etf_row = None
                if not etf_df.empty:
                    match   = etf_df[etf_df["报告�?].str[:7] == period[:7]]
                    etf_row = match.iloc[0] if not match.empty else etf_df.iloc[0]

                if etf_row is not None:
                    etf_bond  = etf_row["债券%"]
                    etf_cash  = etf_row["现金%"]
                    # 底层ETF股票仓位也用同口径：100 - 现金 - 债券
                    etf_stock = round(100 - etf_cash - etf_bond, 2)
                    # 实际股票% = 持ETF% × ETF股票%
                    stock_pct = round(feeder_etf_pct * etf_stock / 100, 2)
                    # 总拖�?= feeder现金 + feeder债券 + 持ETF% × ETF拖累
                    drag_pct  = round(
                        cash_pct + bond_pct + feeder_etf_pct * (etf_cash + etf_bond) / 100, 2
                    )
                else:
                    print(f"  �?{code} {period} 底层ETF {etf_code} 无数�?)
                    stock_pct = feeder_etf_pct
                    drag_pct  = round(cash_pct + bond_pct, 2)

            records.append({
                "系列":           series,
                "基金代码":       code,
                "基金名称":       name,
                "类型":           ftype,
                "报告�?:         period,
                "季度标签":       ql,
                "股票仓位%":      stock_pct,
                "现金%":          cash_pct,
                "债券%":          bond_pct,
                "现金+债券拖累%": drag_pct,
                "净资产(�?":     row.get("净资产(�?", 0),
            })

    if not records:
        print("�?无数�?)
        return None

    df_all = pd.DataFrame(records).sort_values(["系列", "基金代码", "季度标签"])
    cols   = sorted(df_all["季度标签"].unique())

    print(f"\n{'='*65}")
    print("  各基金股票实际仓�?")
    print(f"{'='*65}")
    for series, grp in df_all.groupby("系列"):
        print(f"\n【{series}�?)
        pivot = grp.pivot_table(
            index=["基金代码", "基金名称", "类型"],
            columns="季度标签", values="股票仓位%", aggfunc="first"
        ).reindex(columns=cols)
        print(pivot.to_string())

    print(f"\n{'='*65}")
    print("  各系列平均股票仓�?（等权）")
    print(f"{'='*65}")
    avg = df_all.groupby(["系列","季度标签"])["股票仓位%"].mean().round(2).unstack().reindex(columns=cols)
    print(avg.to_string())

    print(f"\n{'='*65}")
    print("  各系列平均现�?债券拖累%")
    print(f"{'='*65}")
    drag = df_all.groupby(["系列","季度标签"])["现金+债券拖累%"].mean().round(2).unstack().reindex(columns=cols)
    print(drag.to_string())

    out = f"qdii_stock_ratios_{date.today().strftime('%Y%m%d')}.csv"
    df_all.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"\n�?已保�? {out}")
    return df_all


if __name__ == "__main__":
    main(n_periods=4)
