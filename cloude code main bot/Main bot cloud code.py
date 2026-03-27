"""
============================================================
  AI-Powered Multi-Strategy Backtesting Engine
  Strategies : Adaptive Regime, Trend DXY, Smart Bot
  Symbols    : BTCUSD, XAUUSD  |  TFs: M1, M5, M15, H1
  Data       : CSV  cols → timestamp, o, h, l, c, v
============================================================
"""

import os, sys, warnings
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.gridspec as gridspec
import pandas_ta as ta

warnings.filterwarnings("ignore")

# ── Color Palette ─────────────────────────────────────────
C = {
    "bg": "#0d1117", "panel": "#161b22", "sub": "#8b949e",
    "text": "#c9d1d9", "grid": "#30363d", "green": "#2ea043",
    "red": "#f85149", "blue": "#58a6ff", "orange": "#db6d28",
    "yellow": "#d29922", "white": "#ffffff", "teal": "#2dd4bf"
}

# ═══════════════════════════════════════════════════════════
# 1.  DATA LAYER
# ═══════════════════════════════════════════════════════════
def load_csv(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    ts_col = next((c for c in df.columns if c in ("timestamp", "date", "datetime", "time", "date/time")), df.columns[0])
    if df[ts_col].dtype in (np.int64, np.float64) or pd.api.types.is_numeric_dtype(df[ts_col]):
        df["timestamp"] = pd.to_datetime(df[ts_col], unit='ms', errors='coerce')
    else:
        df["timestamp"] = pd.to_datetime(df[ts_col], errors='coerce')
        
    df.set_index("timestamp", inplace=True)
    df = df.rename(columns={"open":"o","high":"h","low":"l","close":"c","volume":"v"})
    cols_to_keep = [c for c in ["o","h","l","c","v"] if c in df.columns]
    df = df[cols_to_keep].apply(pd.to_numeric, errors="coerce").dropna(subset=["o","h","l","c"])
    return df

# ═══════════════════════════════════════════════════════════
# 2. MTF DATA & INDICATORS
# ═══════════════════════════════════════════════════════════
def add_base_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["session"] = "ASIAN"
    df.loc[(df.index.hour >= 7)  & (df.index.hour < 12), "session"] = "LONDON"
    df.loc[(df.index.hour >= 12) & (df.index.hour < 17), "session"] = "NY"
    df.loc[(df.index.hour >= 7)  & (df.index.hour < 17) & (df.index.hour < 12), "session"] = "LONDON"
    return df

def build_adaptive_regime_data(m1_path, m15_path) -> pd.DataFrame:
    df_m1 = load_csv(m1_path)
    df_m1 = add_base_indicators(df_m1)
    df_m1["ema_8"] = ta.ema(df_m1["c"], length=8)
    df_m1["rsi"] = ta.rsi(df_m1["c"], length=14)
    bb = ta.bbands(df_m1["c"], length=20, std=2.5)
    if bb is not None: df_m1 = pd.concat([df_m1, bb], axis=1)
    df_m1["atr"] = ta.atr(df_m1["h"], df_m1["l"], df_m1["c"], length=14)
    df_m15 = load_csv(m15_path)
    adx_res = ta.adx(df_m15["h"], df_m15["l"], df_m15["c"], length=14)
    if adx_res is not None:
        df_m15 = pd.concat([df_m15, adx_res], axis=1)
        adx_col = [c for c in adx_res.columns if 'ADX' in c][0]
        df_m1 = df_m1.join(df_m15[[adx_col]].rename(columns={adx_col: "adx_m15"}), how='left').ffill()
    else: df_m1["adx_m15"] = np.nan
    return df_m1.dropna()

def build_trend_dxy_data(m1_path, m5_path, m15_path, dxy_m15_path) -> pd.DataFrame:
    df_m1 = load_csv(m1_path)
    df_m1 = add_base_indicators(df_m1)
    df_m1["ema_8"] = ta.ema(df_m1["c"], length=8)
    df_m1["rsi"] = ta.rsi(df_m1["c"], length=14)
    df_m1["atr"] = ta.atr(df_m1["h"], df_m1["l"], df_m1["c"], length=14)
    
    df_m5 = load_csv(m5_path)
    df_m5["m5_fast"] = ta.ema(df_m5["c"], length=10)
    df_m5["m5_slow"] = ta.ema(df_m5["c"], length=30)
    df_m1 = df_m1.join(df_m5[["m5_fast", "m5_slow"]], how='left').ffill()
    
    df_m15 = load_csv(m15_path)
    df_m15["m15_fast"] = ta.ema(df_m15["c"], length=10)
    df_m15["m15_slow"] = ta.ema(df_m15["c"], length=30)
    df_m1 = df_m1.join(df_m15[["m15_fast", "m15_slow"]], how='left').ffill()
    
    df_dxy = load_csv(dxy_m15_path)
    df_dxy["dxy_ema_50"] = ta.ema(df_dxy["c"], length=50)
    df_dxy["dxy_close"] = df_dxy["c"]
    df_m1 = df_m1.join(df_dxy[["dxy_close", "dxy_ema_50"]], how='left').ffill()
    return df_m1.dropna()

def build_smart_bot_data(m15_path, h1_path) -> pd.DataFrame:
    df_m15 = load_csv(m15_path)
    df_m15 = add_base_indicators(df_m15)
    df_m15["atr"] = ta.atr(df_m15["h"], df_m15["l"], df_m15["c"], length=14)
    df_m15["atr_sma"] = ta.sma(df_m15["atr"], length=50)
    df_m15["m15_fast"] = ta.ema(df_m15["c"], length=10)
    df_m15["m15_slow"] = ta.ema(df_m15["c"], length=30)
    
    df_h1 = load_csv(h1_path)
    df_h1["h1_fast"] = ta.ema(df_h1["c"], length=10)
    df_h1["h1_slow"] = ta.ema(df_h1["c"], length=30)
    df_m15 = df_m15.join(df_h1[["h1_fast", "h1_slow"]], how='left').ffill()
    return df_m15.dropna()

# ═══════════════════════════════════════════════════════════
# 3. STRATEGIES
# ═══════════════════════════════════════════════════════════
def strategy_adaptive_regime(df: pd.DataFrame, account=10000) -> pd.DataFrame:
    trades = []
    position = None
    bb_low_col = [c for c in df.columns if 'BBL' in c][0]
    for i in range(1, len(df)):
        row = df.iloc[i]
        if position is None:
            if row["session"] == "ASIAN": continue
            is_trending = row["adx_m15"] > 25
            is_ranging = row["adx_m15"] < 20
            buy_signal = False
            if is_trending:
                if row["l"] <= row["ema_8"] <= row["h"] and row["rsi"] > 45:
                    buy_signal = True
            elif is_ranging:
                if row["l"] <= row[bb_low_col] and row["rsi"] < 30:
                    buy_signal = True
                    
            if buy_signal:
                sl_dist = 2.0 * row["atr"]
                if sl_dist <= 0: continue
                sl_price = row["c"] - sl_dist
                pos_size = (account * 0.01) / sl_dist
                position = {
                    "dir": "LONG", "entry": row["c"], "sl": sl_price, "entry_idx": i,
                    "entry_time": df.index[i], "session": row["session"], 
                    "position_size": pos_size, "trail": sl_price
                }
        else:
            position["trail"] = max(position["trail"], row["h"] - 2.0 * row["atr"])
            if row["l"] <= position["trail"]:
                pnl_pct = (position["trail"] - position["entry"]) / position["entry"]
                res = "WIN" if pnl_pct > 0 else "LOSS"
                trades.append({
                    "strategy": "Adaptive_Regime", "direction": "LONG",
                    "entry_time": position["entry_time"], "exit_time": df.index[i],
                    "entry_price": position["entry"], "exit_price": position["trail"],
                    "pnl_pct": pnl_pct * 100, "result": res,
                    "session": position["session"], "bars_held": i - position["entry_idx"],
                    "position_size": position["position_size"]
                })
                position = None
    return pd.DataFrame(trades)

def strategy_trend_dxy(df: pd.DataFrame, account=10000) -> pd.DataFrame:
    trades = []
    position = None
    for i in range(1, len(df)):
        row = df.iloc[i]
        if position is None:
            if row["session"] == "ASIAN": continue
            if (row["m5_fast"] > row["m5_slow"]) and (row["m15_fast"] > row["m15_slow"]) and (row["dxy_close"] < row["dxy_ema_50"]):
                if row["l"] <= row["ema_8"] <= row["h"] and row["rsi"] > 45:
                    sl_dist = 2.0 * row["atr"]
                    if sl_dist <= 0: continue
                    sl_price = row["c"] - sl_dist
                    position = {
                        "dir": "LONG", "entry": row["c"], "sl": sl_price, "entry_idx": i,
                        "entry_time": df.index[i], "session": row["session"],
                        "position_size": (account * 0.01) / sl_dist, "trail": sl_price
                    }
        else:
            position["trail"] = max(position["trail"], row["h"] - 2.0 * row["atr"])
            if row["l"] <= position["trail"]:
                pnl_pct = (position["trail"] - position["entry"]) / position["entry"]
                trades.append({
                    "strategy": "Trend_DXY", "direction": "LONG", "entry_time": position["entry_time"], 
                    "exit_time": df.index[i], "entry_price": position["entry"], "exit_price": position["trail"],
                    "pnl_pct": pnl_pct * 100, "result": "WIN" if pnl_pct > 0 else "LOSS",
                    "session": position["session"], "bars_held": i - position["entry_idx"],
                    "position_size": position["position_size"]
                })
                position = None
    return pd.DataFrame(trades)

def strategy_smart_bot(df: pd.DataFrame, account=10000) -> pd.DataFrame:
    trades = []
    position = None
    for i in range(1, len(df)):
        row = df.iloc[i]
        vol_ratio = row["atr"] / row["atr_sma"] if row["atr_sma"] > 0 else 1.0
        mock_ai_score = min(vol_ratio * 65.0, 95.0)
        
        if position is None:
            if row["session"] == "ASIAN": continue
            if (row["atr"] > row["atr_sma"]) and (row["m15_fast"] > row["m15_slow"]) and (row["h1_fast"] > row["h1_slow"]) and mock_ai_score >= 70:
                sl_dist = 1.0 * row["atr"]
                if sl_dist <= 0: continue
                sl_price = row["c"] - sl_dist
                position = {
                    "dir": "LONG", "entry": row["c"], "sl": sl_price, "tp": row["c"] + 5.0 * row["atr"],
                    "entry_idx": i, "entry_time": df.index[i], "session": row["session"],
                    "position_size": (account * 0.01) / sl_dist, "break_even_activated": False, 
                    "trail": sl_price, "entry_atr": row["atr"]
                }
        else:
            if not position["break_even_activated"]:
                if row["h"] >= position["entry"] + 0.5 * position["entry_atr"]:
                    position["break_even_activated"] = True
                    position["trail"] = position["entry"]  
            else:
                position["trail"] = max(position["trail"], row["h"] - 1.0 * row["atr"])
                
            hit_tp = row["h"] >= position["tp"]
            hit_sl = row["l"] <= position["trail"]
            
            if hit_tp or hit_sl:
                exit_price = position["tp"] if hit_tp else position["trail"]
                pnl_pct = (exit_price - position["entry"]) / position["entry"]
                res = "WIN" if pnl_pct > 0 else "LOSS"
                if hit_tp: res = "WIN"
                
                trades.append({
                    "strategy": "Smart_Bot", "direction": "LONG", "entry_time": position["entry_time"], 
                    "exit_time": df.index[i], "entry_price": position["entry"], "exit_price": exit_price,
                    "pnl_pct": pnl_pct * 100, "result": res, "session": position["session"], 
                    "bars_held": i - position["entry_idx"], "position_size": position["position_size"]
                })
                position = None
    return pd.DataFrame(trades)

# ═══════════════════════════════════════════════════════════
# 4. METRICS & VISUALISATIONS
# ═══════════════════════════════════════════════════════════
def compute_metrics(trades: pd.DataFrame, label: str) -> dict:
    if trades.empty: return {"label": label, "trades": 0}
    wins = trades[trades["result"] == "WIN"]
    loss = trades[trades["result"] == "LOSS"]
    wr = len(wins) / len(trades) * 100
    avg_w = wins["pnl_pct"].mean() if len(wins) else 0
    avg_l = abs(loss["pnl_pct"].mean()) if len(loss) else 1
    pf = (len(wins) * avg_w) / (len(loss) * avg_l + 1e-9)
    equity = (1 + trades["pnl_pct"] / 100).cumprod()
    roll_max = equity.cummax()
    dd = (equity - roll_max) / roll_max * 100
    daily_ret = trades.set_index("exit_time")["pnl_pct"].resample("D").sum().dropna()
    sharpe = (daily_ret.mean() / (daily_ret.std() + 1e-9)) * np.sqrt(252)

    return {
        "label": label, "trades": len(trades),
        "win_rate": round(wr, 1), "profit_factor": round(pf, 2),
        "total_return": round((equity.iloc[-1] - 1) * 100, 2),
        "sharpe": round(sharpe, 2), "max_dd": round(dd.min(), 2),
        "expectancy": round(trades["pnl_pct"].mean(), 3),
        "profit_$_10k_act": round(((equity.iloc[-1] - 1)) * 10000, 2)
    }

def fig_equity_comparison(results: dict, out_path: str):
    keys = [k for k in results.keys() if results[k].get("trades", 0) > 0]
    if not keys: return
    
    fig, axes = plt.subplots(2, 2, figsize=(16, 10))
    fig.patch.set_facecolor(C["bg"])
    fig.suptitle("📈  Equity Curves — $10k Initial Capital", color=C["text"], fontsize=14, fontweight="bold", y=0.98)
    
    colors = [C["blue"], C["orange"], C["green"], C["teal"]]
    
    for ax, key, color in zip(axes.flat, keys, colors[:len(keys)]):
        df = results[key].get("trades_df")
        if df is None or df.empty: continue
        ax.set_facecolor(C["panel"])
        ax.grid(True, alpha=0.3)
        ax.set_title(key, color=C["text"], fontsize=10)
        
        eq = 10000 * (1 + df.set_index("exit_time")["pnl_pct"] / 100).cumprod()
        ax.plot(eq.index, eq.values, color=color, lw=1.5, label=key)
        
        roll_max = eq.cummax()
        ax.fill_between(eq.index, eq.values, roll_max.values, where=eq<roll_max, alpha=0.15, color=color)
        ax.legend(fontsize=8, facecolor=C["panel"], edgecolor=C["grid"], labelcolor=C["text"])
        ax.tick_params(colors=C["sub"])
        plt.setp(ax.xaxis.get_majorticklabels(), rotation=30, ha="right")

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(out_path, dpi=150, facecolor=C["bg"])
    plt.close()

def fig_summary_dashboard(results: dict, out_path: str):
    keys = list(results.keys())
    if not keys: return
    fig = plt.figure(figsize=(18, 10))
    fig.patch.set_facecolor(C["bg"])
    gs  = gridspec.GridSpec(2, 2, figure=fig, hspace=0.35, wspace=0.35)
    fig.suptitle("🏆  Executive Dashboard — Best Strategy Analysis", color=C["white"], fontsize=14, fontweight="bold")

    # Metrics Table
    ax_tbl = fig.add_subplot(gs[0, :])
    ax_tbl.set_facecolor(C["panel"]); ax_tbl.axis("off")
    col_headers = ["Strategy Profile", "Trades", "Win%", "Total Ret%", "Profit ($10K Acct)", "Max DD%", "Sharpe", "Profit Factor"]
    rows, row_colors = [], []
    
    for k in keys:
        m = results[k]
        if m.get("trades", 0) == 0: continue
        rows.append([
            k, m["trades"], f"{m['win_rate']}%", f"{m['total_return']}%",
            f"${m['profit_$_10k_act']:,.2f}", f"{m['max_dd']}%", m["sharpe"], m["profit_factor"]
        ])
        bg = "#1a3a1a" if m['total_return'] > 50 else ("#3a1a1a" if m['total_return'] < 0 else C["panel"])
        row_colors.append([bg] * len(col_headers))

    if rows:
        tbl = ax_tbl.table(cellText=rows, colLabels=col_headers, cellLoc="center", loc="center", cellColours=row_colors)
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(10)
        tbl.scale(1, 2)
        for (r, c), cell in tbl.get_celld().items():
            cell.set_edgecolor(C["grid"]); cell.set_text_props(color=C["text"])
            if r == 0: cell.set_facecolor(C["blue"]); cell.set_text_props(color=C["white"], fontweight="bold")

    # Bar chart 1: Profit in $
    ax_prof = fig.add_subplot(gs[1, 0])
    ax_prof.set_facecolor(C["panel"])
    ax_prof.set_title("Total Profit ($) on $10,000 Account", color=C["text"], fontsize=11)
    profits = [results[k].get("profit_$_10k_act", 0) for k in keys if results[k].get("trades",0)>0]
    valid_keys = [k for k in keys if results[k].get("trades",0)>0]
    y = np.arange(len(valid_keys))
    colors = [C["blue"] if p > 0 else C["red"] for p in profits]
    ax_prof.barh(y, profits, 0.5, color=colors)
    ax_prof.set_yticks(y); ax_prof.set_yticklabels(valid_keys, fontsize=9)
    ax_prof.tick_params(colors=C["sub"])
    ax_prof.grid(True, axis="x", alpha=0.3)

    # Bar chart 2: Win Rate vs. Sharpe
    ax_sh = fig.add_subplot(gs[1, 1])
    ax_sh.set_facecolor(C["panel"])
    ax_sh.set_title("Win Rate (%) & Sharpe Quality", color=C["text"], fontsize=11)
    wr = [results[k].get("win_rate", 0) for k in valid_keys]
    ax_sh.barh(y, wr, 0.5, color=C["teal"])
    for i, _ in enumerate(valid_keys):
        ax_sh.text(wr[i] + 0.5, i, f"Sharpe: {results[valid_keys[i]].get('sharpe',0)}", va="center", color=C["text"], fontsize=9)
    ax_sh.set_yticks(y); ax_sh.set_yticklabels(valid_keys, fontsize=9)
    ax_sh.tick_params(colors=C["sub"])
    ax_sh.grid(True, axis="x", alpha=0.3)

    plt.savefig(out_path, dpi=150, facecolor=C["bg"], bbox_inches="tight")
    plt.close()


# ═══════════════════════════════════════════════════════════
# 5. ORCHESTRATOR
# ═══════════════════════════════════════════════════════════
def run_backtest(csv_paths: dict = None, output_dir: str = r"C:\\Users\\sanaskri\\Desktop\\main_bot\\backtest_outputs"):
    if csv_paths is None: csv_paths = {}
    os.makedirs(output_dir, exist_ok=True)
    all_trades = []
    results = {}
    print("\n" + "="*60)
    print("  🚀  AI Multi-Strategy Backtesting Engine")
    print("="*60)

    # 1. Adaptive Regime (XAUUSD)
    if "XAUUSD_M1" in csv_paths and "XAUUSD_M15" in csv_paths:
        print("\n▶  Processing Adaptive Regime [XAUUSD] ...")
        df_ad = build_adaptive_regime_data(csv_paths["XAUUSD_M1"], csv_paths["XAUUSD_M15"])
        res_ad = strategy_adaptive_regime(df_ad)
        if not res_ad.empty:
            res_ad["symbol"] = "XAUUSD"
            res_ad["timeframe"] = "M1"
            all_trades.append(res_ad)
            m = compute_metrics(res_ad, "Adaptive_Regime")
            m["trades_df"] = res_ad
            results["XAUUSD_M1_Adaptive_Regime"] = m
            print(f"   ✅ {len(res_ad)} trades | Profit (${(m['profit_$_10k_act']):,.2f}) | WR={m['win_rate']}%")

    # 2. Trend DXY (BTCUSD)
    if all(k in csv_paths for k in ["BTCUSD_M1", "BTCUSD_M5", "BTCUSD_M15", "DXY_M15"]):
        print("\n▶  Processing Trend DXY [BTCUSD] ...")
        df_td = build_trend_dxy_data(csv_paths["BTCUSD_M1"], csv_paths["BTCUSD_M5"], csv_paths["BTCUSD_M15"], csv_paths["DXY_M15"])
        res_td = strategy_trend_dxy(df_td)
        if not res_td.empty:
            res_td["symbol"] = "BTCUSD"
            res_td["timeframe"] = "M1"
            all_trades.append(res_td)
            m = compute_metrics(res_td, "Trend_DXY")
            m["trades_df"] = res_td
            results["BTCUSD_M1_Trend_DXY"] = m
            print(f"   ✅ {len(res_td)} trades | Profit (${(m['profit_$_10k_act']):,.2f}) | WR={m['win_rate']}%")

    # 3. Smart Bot (BTCUSD & XAUUSD on M15)
    for sym in ["BTCUSD", "XAUUSD"]:
        k_15, k_h1 = f"{sym}_M15", f"{sym}_H1"
        if k_15 in csv_paths and k_h1 in csv_paths:
            print(f"\n▶  Processing Smart Bot [{sym}] ...")
            df_sm = build_smart_bot_data(csv_paths[k_15], csv_paths[k_h1])
            res_sm = strategy_smart_bot(df_sm)
            if not res_sm.empty:
                res_sm["symbol"] = sym
                res_sm["timeframe"] = "M15"
                all_trades.append(res_sm)
                m = compute_metrics(res_sm, "Smart_Bot")
                m["trades_df"] = res_sm
                results[f"{sym}_M15_Smart_Bot"] = m
                print(f"   ✅ {len(res_sm)} trades | Profit (${(m['profit_$_10k_act']):,.2f}) | WR={m['win_rate']}%")

    if all_trades:
        log_path = os.path.join(output_dir, "trade_log.csv")
        pd.concat(all_trades, ignore_index=True).to_csv(log_path, index=False)
        print(f"\n  📋  Trade log saved → {log_path} ({sum(len(t) for t in all_trades)} total trades)")

    print("\n  🎨  Generating visualisations...")
    fig_equity_comparison(results, os.path.join(output_dir, "01_mtf_equity_curves.png"))
    fig_summary_dashboard(results, os.path.join(output_dir, "02_mtf_executive_dashboard.png"))

    print("\n" + "="*60)
    print("  ✅  Backtest complete!")
    print(f"  📁  All outputs in: {output_dir}")
    print("="*60)
    return results

if __name__ == "__main__":
    DATA_DIR = r"C:\Users\sanaskri\Desktop\main_bot\historical_data"
    MY_CSV_FILES = {
        "XAUUSD_M1": os.path.join(DATA_DIR, "xauusd-m1-ask-2023-08-20-2025-08-20.csv"),
        "XAUUSD_M15": os.path.join(DATA_DIR, "xauusd-m15-ask-2023-08-20-2025-08-20.csv"),
        "XAUUSD_H1": os.path.join(DATA_DIR, "xauusd-h1-ask-2023-08-20-2025-08-20.csv"),
        "BTCUSD_M1": os.path.join(DATA_DIR, "btcusd-m1-ask-2023-08-20-2025-08-20.csv"),
        "BTCUSD_M5": os.path.join(DATA_DIR, "btcusd-m5-ask-2023-08-20-2025-08-20.csv"),
        "BTCUSD_M15": os.path.join(DATA_DIR, "btcusd-m15-ask-2023-08-20-2025-08-20.csv"),
        "BTCUSD_H1": os.path.join(DATA_DIR, "btcusd-h1-ask-2023-08-20-2025-08-20.csv"),
        "DXY_M15": os.path.join(DATA_DIR, "dollaridxusd-m15-bid-2023-08-20-2025-08-20.csv"),
    }
    run_backtest(csv_paths=MY_CSV_FILES)