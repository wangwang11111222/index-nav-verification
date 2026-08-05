"""
复现易方达标普信息科技指数(161128) 业绩基准
==============================================
业绩基准公式（来自基金合同）:
    标普500信息科技指数收益�?使用估值汇率折�? × 95% + 活期存款利率(税后) × 5%

换算成每日计�?
    benchmark_return(t) = index_return_cny(t) × 0.95 + daily_deposit_rate × 0.05

其中:
    index_return_cny(t) = [S5INFT(t) × USDCNY(t)] / [S5INFT(t-1) × USDCNY(t-1)] - 1

区间: 2016-12-13 (基金成立�? �?2025-12-31
报告显示: 基准累计收益�?556.24% (A�?，本基金净值增�?79.56%

依赖: pip install yfinance pandas numpy matplotlib
用法: python benchmark_verify_161128.py
"""

import yfinance as yf
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

# ─────────────────────────────────────────────────────────────────────────────
# 配置
# ─────────────────────────────────────────────────────────────────────────────
START_DATE = "2016-12-12"   # 多取一天用于计算首日收�?END_DATE   = "2025-12-31"
FUND_START = "2016-12-13"   # 基金合同生效�?
# SP500 IT指数的可用代�?# ^SP500-45  = GICS 45 (Information Technology), 即标�?00信息科技
# XLK        = SPDR Technology Select Sector ETF，紧密跟踪该指数，含分红再投
# USDCNY=X   = 美元兑人民币即期汇率
TICKERS = {
    "SP500IT": "^SP500-45",   # 首选：指数本身（价格指数，不含分红�?    "XLK":     "XLK",          # 备选：ETF（total return近似�?    "USDCNY":  "USDCNY=X",    # 美元兑人民币
}

# 中国人民银行活期存款基准利率历史（税前）
# 税后 = 税前 × (1 - 20%)
# 基金合同里写的是"活期存款利率(税后)"
DEPOSIT_RATE_SCHEDULE = [
    # (生效�? 税前年率)
    ("2015-10-24", 0.0035),   # 0.35%，此后未调整�?025年末
    # 注：2020年后实际执行利率各行有差异，挂牌利率维持0.35%
    # 如需精确，可改为逐年实际利率
]

# ─────────────────────────────────────────────────────────────────────────────
# 1. 下载数据
# ─────────────────────────────────────────────────────────────────────────────
def download_data(tickers: dict, start: str, end: str) -> dict:
    """下载所需数据，带fallback逻辑"""
    results = {}
    
    print("=" * 60)
    print("下载市场数据...")
    print("=" * 60)
    
    for name, ticker in tickers.items():
        print(f"  {name} ({ticker})...", end=" ")
        try:
            df = yf.download(ticker, start=start, end=end, 
                           auto_adjust=True, progress=False)
            if df.empty:
                print("无数�?")
            else:
                # yfinance返回MultiIndex columns时处�?                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.droplevel(1)
                close = df['Close'].dropna()
                results[name] = close
                print(f"OK ({len(close)}�? {close.index[0].date()} ~ {close.index[-1].date()})")
        except Exception as e:
            print(f"失败: {e}")
    
    return results


# ─────────────────────────────────────────────────────────────────────────────
# 2. 构建存款利率时间序列（日频）
# ─────────────────────────────────────────────────────────────────────────────
def build_deposit_rate_series(schedule: list, index: pd.DatetimeIndex) -> pd.Series:
    """构建每日活期存款利率（税后）序列"""
    # 日化利率（单利近似）= 年率 × (1-20%) / 365
    rates = pd.Series(index=index, dtype=float)
    
    schedule_sorted = sorted(schedule, key=lambda x: x[0])
    
    for i, (date_str, annual_rate) in enumerate(schedule_sorted):
        start = pd.Timestamp(date_str)
        end_bound = (pd.Timestamp(schedule_sorted[i+1][0]) 
                     if i+1 < len(schedule_sorted) else pd.Timestamp("2099-12-31"))
        mask = (rates.index >= start) & (rates.index < end_bound)
        # 税后日化单利
        daily_rate = annual_rate * (1 - 0.20) / 365
        rates[mask] = daily_rate
    
    # 填充最早一�?    first_date = pd.Timestamp(schedule_sorted[0][0])
    rates[rates.index < first_date] = schedule_sorted[0][1] * (1 - 0.20) / 365
    
    return rates.ffill().bfill()


# ─────────────────────────────────────────────────────────────────────────────
# 3. 核心：计算业绩基�?# ─────────────────────────────────────────────────────────────────────────────
def calc_benchmark(sp500it: pd.Series, usdcny: pd.Series, 
                   deposit_rates: pd.Series) -> pd.Series:
    """
    每日计算基准净�?    
    基准公式�?        benchmark_daily_return = index_cny_return × 0.95 + deposit_daily_rate × 0.05
    
    其中�?        index_cny_return(t) = SP500IT(t)*USDCNY(t) / SP500IT(t-1)*USDCNY(t-1) - 1
    """
    # 对齐到共同交易日（取交集�?    # 注意：SP500IT是美股，USDCNY是外汇市场，节假日略有差�?    common_idx = sp500it.index.intersection(usdcny.index)
    common_idx = common_idx[common_idx >= FUND_START]
    
    sp500it_c = sp500it.reindex(common_idx).ffill()
    usdcny_c  = usdcny.reindex(common_idx).ffill()
    
    # 人民币计价的指数�?    index_cny = sp500it_c * usdcny_c
    
    # 每日收益�?    index_cny_ret = index_cny.pct_change()
    
    # 活期存款每日收益率（已日化）
    deposit_daily = deposit_rates.reindex(common_idx).ffill()
    
    # 基准每日收益�?    benchmark_ret = index_cny_ret * 0.95 + deposit_daily * 0.05
    
    # 累计净值（�?开始）
    benchmark_nav = (1 + benchmark_ret.fillna(0)).cumprod()
    # 第一天设�?
    benchmark_nav = benchmark_nav / benchmark_nav.iloc[0]
    
    return benchmark_nav, index_cny_ret, deposit_daily


# ─────────────────────────────────────────────────────────────────────────────
# 4. 分析与输�?# ─────────────────────────────────────────────────────────────────────────────
def analyze(benchmark_nav: pd.Series, sp500it: pd.Series, 
            usdcny: pd.Series, index_cny_ret: pd.Series):
    
    print("\n" + "=" * 60)
    print("业绩基准复现结果")
    print("=" * 60)
    
    start = benchmark_nav.index[0]
    end   = benchmark_nav.index[-1]
    
    # 基准累计收益
    total_return_bm = benchmark_nav.iloc[-1] - 1
    
    # SP500IT美元收益（含分红？取决于用^SP500-45还是XLK�?    sp500it_aligned = sp500it.reindex(benchmark_nav.index).ffill()
    total_return_usd = sp500it_aligned.iloc[-1] / sp500it_aligned.iloc[0] - 1
    
    # USDCNY变化
    usdcny_start = usdcny.loc[usdcny.index >= start].iloc[0]
    usdcny_end   = usdcny.loc[usdcny.index <= end].iloc[-1]
    fx_change    = usdcny_end / usdcny_start - 1  # 正数=人民币贬�?对基金有�?    
    # SP500IT人民币收益（不加权）
    index_cny_start = sp500it_aligned.iloc[0] * usdcny_start
    index_cny_end   = sp500it_aligned.iloc[-1] * usdcny_end
    total_return_cny = index_cny_end / index_cny_start - 1
    
    print(f"\n区间: {start.date()} �?{end.date()}")
    print(f"\n【汇率�?)
    print(f"  USDCNY 起始: {usdcny_start:.4f}")
    print(f"  USDCNY 终止: {usdcny_end:.4f}")
    print(f"  变化: {fx_change*100:+.2f}%  {'(人民币贬值→有利)' if fx_change > 0 else '(人民币升值→不利)'}")
    
    print(f"\n【标�?00信息科技指数 (^SP500-45)�?)
    print(f"  美元涨幅: {total_return_usd*100:.2f}%")
    print(f"  人民币涨�?含汇�?: {total_return_cny*100:.2f}%")
    
    print(f"\n【业绩基准（本脚本复现）�?)
    print(f"  累计收益�? {total_return_bm*100:.2f}%")
    print(f"  �?指数人民币涨�?× 0.95 + 存款利率 × 0.05 的复利累�?)
    
    print(f"\n【年报披露值�?)
    print(f"  基准累计收益�?A�?: 556.24%")
    print(f"  差异: {(total_return_bm - 5.5624)*100:.2f}% pts")
    print(f"  (差异来源: 基准用收盘估值汇率而非即期汇率、存款利率精确分段等)")
    
    # 按年分析
    print(f"\n【逐年分析�?)
    print(f"{'年份':>6} {'基准':>10} {'SP500IT(USD)':>14} {'USDCNY年变�?:>14}")
    print("-" * 50)
    
    years = sorted(benchmark_nav.index.year.unique())
    for yr in years:
        yr_mask = benchmark_nav.index.year == yr
        yr_bm   = benchmark_nav[yr_mask]
        yr_sp   = sp500it_aligned[yr_mask]
        yr_fx   = usdcny.reindex(yr_bm.index).ffill()
        
        if len(yr_bm) < 2:
            continue
        
        bm_ret  = yr_bm.iloc[-1] / yr_bm.iloc[0] - 1
        sp_ret  = yr_sp.iloc[-1] / yr_sp.iloc[0] - 1 if len(yr_sp) > 1 else np.nan
        fx_ret  = yr_fx.iloc[-1] / yr_fx.iloc[0] - 1 if len(yr_fx) > 1 else np.nan
        
        print(f"{yr:>6} {bm_ret*100:>9.2f}% {sp_ret*100:>13.2f}% {fx_ret*100:>13.2f}%")
    
    return total_return_bm, total_return_usd, total_return_cny


# ─────────────────────────────────────────────────────────────────────────────
# 5. 画图
# ─────────────────────────────────────────────────────────────────────────────
def plot_results(benchmark_nav: pd.Series, sp500it: pd.Series, 
                 usdcny: pd.Series, fund_nav_a: pd.Series = None):
    """
    画三�?
    1. 基准vs指数(USD)vs指数(CNY) 累计净�?    2. USDCNY汇率走势
    3. 滚动12个月超额收益
    """
    fig, axes = plt.subplots(3, 1, figsize=(14, 15))
    fig.suptitle('易方达标普信息科技指数(161128) 业绩基准复现\n'
                 '基准 = SP500IT(CNY) × 95% + 存款利率(税后) × 5%', 
                 fontsize=13, fontweight='bold')
    
    common = benchmark_nav.index
    sp_aligned  = sp500it.reindex(common).ffill()
    fx_aligned  = usdcny.reindex(common).ffill()
    
    # 归一�?    sp_usd_nav  = sp_aligned / sp_aligned.iloc[0]
    sp_cny_nav  = (sp_aligned * fx_aligned) / (sp_aligned.iloc[0] * fx_aligned.iloc[0])
    
    # --- Plot 1: 累计净值对�?---
    ax1 = axes[0]
    ax1.plot(common, (benchmark_nav - 1) * 100, 
             label='业绩基准(CNY,复现)', color='navy', linewidth=2)
    ax1.plot(common, (sp_cny_nav - 1) * 100, 
             label='SP500IT指数×USDCNY(×95%权重�?', 
             color='steelblue', linewidth=1.5, linestyle='--')
    ax1.plot(common, (sp_usd_nav - 1) * 100, 
             label='SP500IT指数(USD)', color='orange', linewidth=1.5, alpha=0.8)
    if fund_nav_a is not None:
        fund_aligned = fund_nav_a.reindex(common).ffill().dropna()
        fund_nav_norm = (fund_aligned / fund_aligned.iloc[0] - 1) * 100
        ax1.plot(fund_nav_norm.index, fund_nav_norm, 
                 label='基金净值A�?如提�?', color='green', linewidth=1.5)
    
    ax1.set_ylabel('累计涨跌�?(%)')
    ax1.set_title('累计收益对比')
    ax1.legend(loc='upper left')
    ax1.grid(True, alpha=0.3)
    ax1.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f'{x:.0f}%'))
    ax1.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
    
    # 标注年报数据
    ax1.axhline(y=556.24, color='red', linestyle=':', alpha=0.7, linewidth=1)
    ax1.text(common[-1], 556.24, ' 年报基准556.24%', 
             color='red', fontsize=9, va='bottom')
    ax1.axhline(y=479.56, color='green', linestyle=':', alpha=0.7, linewidth=1)
    ax1.text(common[-1], 479.56, ' 年报基金479.56%', 
             color='green', fontsize=9, va='bottom')
    
    # --- Plot 2: 汇率 ---
    ax2 = axes[1]
    fx_plot = usdcny.reindex(common).ffill()
    ax2.plot(common, fx_plot, color='darkred', linewidth=1.5)
    ax2.set_ylabel('USDCNY (越高=人民币越�?')
    ax2.set_title('美元兑人民币汇率 (对基金正向影�?')
    ax2.grid(True, alpha=0.3)
    ax2.axhline(y=fx_plot.iloc[0], color='gray', linestyle='--', alpha=0.5)
    ax2.text(common[10], fx_plot.iloc[0] + 0.02, 
             f'起始 {fx_plot.iloc[0]:.4f}', color='gray', fontsize=9)
    ax2.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
    
    # --- Plot 3: 基准vs指数USD的逐年拆解 ---
    ax3 = axes[2]
    # 逐年收益率对�?    years = sorted(set(common.year))
    bm_annual  = []
    usd_annual = []
    cny_annual = []
    
    nav_prev_bm  = 1.0
    nav_prev_sp  = 1.0
    nav_prev_cny = 1.0
    
    for yr in years:
        mask = common.year == yr
        if mask.sum() < 10:
            continue
        bm_yr  = benchmark_nav[mask]
        sp_yr  = sp_usd_nav[mask]
        cn_yr  = sp_cny_nav[mask]
        
        r_bm  = (bm_yr.iloc[-1]  / bm_yr.iloc[0]  - 1) * 100
        r_sp  = (sp_yr.iloc[-1]  / sp_yr.iloc[0]  - 1) * 100
        r_cny = (cn_yr.iloc[-1]  / cn_yr.iloc[0]  - 1) * 100
        
        bm_annual.append(r_bm)
        usd_annual.append(r_sp)
        cny_annual.append(r_cny)
    
    x = np.arange(len(years))
    w = 0.28
    ax3.bar(x - w, bm_annual,  w, label='业绩基准(CNY)', color='navy', alpha=0.8)
    ax3.bar(x,     cny_annual, w, label='SP500IT×CNY/USD', color='steelblue', alpha=0.8)
    ax3.bar(x + w, usd_annual, w, label='SP500IT(USD)', color='orange', alpha=0.8)
    ax3.set_xticks(x)
    ax3.set_xticklabels([str(y) for y in years], rotation=45)
    ax3.set_ylabel('年度收益�?(%)')
    ax3.set_title('逐年收益率拆�?)
    ax3.legend()
    ax3.grid(True, alpha=0.3, axis='y')
    ax3.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f'{x:.0f}%'))
    ax3.axhline(y=0, color='black', linewidth=0.8)
    
    plt.tight_layout()
    plt.savefig('benchmark_161128.png', dpi=150, bbox_inches='tight')
    print("\n图表已保�? benchmark_161128.png")
    plt.show()


# ─────────────────────────────────────────────────────────────────────────────
# 6. 主程�?# ─────────────────────────────────────────────────────────────────────────────
def main():
    print("\n易方达标普信息科技指数(161128) 业绩基准复现")
    print("=" * 60)
    print("说明:")
    print("  基准 = SP500IT(CNY) × 95% + 活期存款利率(税后) × 5%")
    print("  ^SP500-45 = 价格指数(不含分红)")
    print("  注：年报基准556.24% vs 美股800%+，差异来�?")
    print("    1) 指数是价格指数不含分�?�?低于total return")
    print("    2) USDCNY汇率变化 (贬值利好基�?")
    print("    3) 95%权重 + 存款5%拖累")
    print()
    
    # 下载数据
    data = download_data(TICKERS, START_DATE, END_DATE)
    
    # 检查必要数�?    if 'SP500IT' not in data or data['SP500IT'].empty:
        print("\n⚠️  ^SP500-45 数据不可用，尝试�?XLK 作为代理...")
        if 'XLK' in data and not data['XLK'].empty:
            data['SP500IT'] = data['XLK']
            print("   使用 XLK (SPDR Tech ETF) 代替，含分红再投，收益会略高于价格指�?)
        else:
            print("   XLK 也不可用，请检查网�?yfinance版本")
            return
    
    if 'USDCNY' not in data or data['USDCNY'].empty:
        print("\n⚠️  USDCNY=X 数据不可�?)
        print("   尝试其他汇率ticker...")
        for fx_ticker in ['CNY=X', 'CNYUSD=X']:
            try:
                df = yf.download(fx_ticker, start=START_DATE, end=END_DATE,
                               auto_adjust=True, progress=False)
                if not df.empty:
                    if isinstance(df.columns, pd.MultiIndex):
                        df.columns = df.columns.droplevel(1)
                    close = df['Close'].dropna()
                    # CNY=X �?USD/CNY 还是 CNY/USD�?                    if close.mean() < 1:  # 可能是CNY/USD
                        close = 1 / close
                    data['USDCNY'] = close
                    print(f"   使用 {fx_ticker}: {close.iloc[0]:.4f} ~ {close.iloc[-1]:.4f}")
                    break
            except:
                pass
        
        if 'USDCNY' not in data:
            print("   汇率数据获取失败，使用粗略估计�?)
            # 历史关键节点（人工输入兜底）
            fx_points = {
                '2016-12-13': 6.9085,
                '2018-01-02': 6.5062,
                '2019-12-31': 6.9632,
                '2020-12-31': 6.5249,
                '2021-12-31': 6.3726,
                '2022-12-30': 6.8972,
                '2023-12-29': 7.0827,
                '2024-12-31': 7.2986,
                '2025-12-31': 7.2800,  # 估计�?            }
            idx = pd.date_range(START_DATE, END_DATE, freq='B')
            fx = pd.Series(index=idx, dtype=float)
            for d, v in fx_points.items():
                close_dates = fx.index[fx.index >= d]
                if len(close_dates) > 0:
                    fx[close_dates[0]] = v
            data['USDCNY'] = fx.interpolate(method='time').ffill().bfill()
            print("   使用手动汇率节点插值（精度有限�?)
    
    sp500it = data['SP500IT']
    usdcny  = data['USDCNY']
    
    # 构建存款利率序列
    all_dates = pd.date_range(START_DATE, END_DATE, freq='D')
    deposit_rates = build_deposit_rate_series(DEPOSIT_RATE_SCHEDULE, all_dates)
    
    # 计算基准
    benchmark_nav, index_cny_ret, deposit_daily = calc_benchmark(
        sp500it, usdcny, deposit_rates
    )
    
    # 分析输出
    total_bm, total_usd, total_cny = analyze(benchmark_nav, sp500it, usdcny, index_cny_ret)
    
    # ── 额外验证：分段区�?──
    print("\n" + "=" * 60)
    print("分段区间验证（对应年报数据）")
    print("=" * 60)
    
    periods = {
        "过去一�?(2025)":     ("2024-12-31", "2025-12-31", 19.69),
        "过去三年 (2023-2025)": ("2022-12-31", "2025-12-31", 152.69),
        "过去五年 (2021-2025)": ("2020-12-31", "2025-12-31", 156.48),
        "自成�?(2016-2025)":   (FUND_START,  "2025-12-31", 556.24),
    }
    
    print(f"{'区间':<25} {'复现�?:>10} {'年报�?:>10} {'差异':>10}")
    print("-" * 58)
    
    for period_name, (s, e, reported) in periods.items():
        try:
            mask = (benchmark_nav.index >= s) & (benchmark_nav.index <= e)
            sub  = benchmark_nav[mask]
            if len(sub) > 1:
                ret = (sub.iloc[-1] / sub.iloc[0] - 1) * 100
                diff = ret - reported
                print(f"{period_name:<25} {ret:>9.2f}% {reported:>9.2f}% {diff:>+9.2f}%")
        except Exception as ex:
            print(f"{period_name:<25} 计算失败: {ex}")
    
    # 画图
    try:
        plot_results(benchmark_nav, sp500it, usdcny)
    except Exception as e:
        print(f"\n画图失败 (可忽�?: {e}")
    
    # 导出数据
    out_df = pd.DataFrame({
        'benchmark_nav':   benchmark_nav,
        'sp500it_usd':     sp500it.reindex(benchmark_nav.index).ffill(),
        'usdcny':          usdcny.reindex(benchmark_nav.index).ffill(),
        'index_cny_ret':   index_cny_ret,
    })
    out_df.to_csv('benchmark_161128_data.csv')
    print("\n数据已导�? benchmark_161128_data.csv")
    
    # ── 关键问题解答 ──
    print("\n" + "=" * 60)
    print("结论：为什么基�?56%而非800%+?")
    print("=" * 60)
    
    sp_aligned = sp500it.reindex(benchmark_nav.index).ffill()
    sp_total_usd = sp_aligned.iloc[-1] / sp_aligned.iloc[0] - 1
    fx_start = usdcny.reindex(benchmark_nav.index).ffill().iloc[0]
    fx_end   = usdcny.reindex(benchmark_nav.index).ffill().iloc[-1]
    fx_impact = fx_end / fx_start - 1
    
    # 人民币计价后的指�?    index_cny_total = (sp_aligned.iloc[-1] * fx_end) / (sp_aligned.iloc[0] * fx_start) - 1
    
    print(f"1. SP500IT 美元涨幅: {sp_total_usd*100:.2f}%")
    print(f"   ⚠️  注意：^SP500-45是价格指数，不含股息再投�?)
    print(f"   含分红total return的XLK会更高，但基准用的就是价格指�?)
    print(f"\n2. USDCNY 变化: {fx_start:.4f}→{fx_end:.4f} ({fx_impact*100:+.2f}%)")
    print(f"   {'人民币贬值，汇率对基金正�? if fx_impact>0 else '人民币升值，汇率对基金负�?}")
    print(f"\n3. 指数人民币涨幅（价格指数×汇率�? {index_cny_total*100:.2f}%")
    print(f"\n4. 业绩基准 = 指数CNY × 95% + 存款 × 5%（复利计算）")
    print(f"   复现�? {(total_bm)*100:.2f}%  |  年报�? 556.24%")
    print(f"\n5. 残差分析（差异来源）:")
    print(f"   - 基金合同�?估值汇�?（非Bloomberg即期），略有差异")
    print(f"   - 存款利率分段精度�?020年后各行实际利率可能低于挂牌0.35%")
    print(f"   - ^SP500-45周末/节假日数据填充方�?)


if __name__ == "__main__":
    main()
