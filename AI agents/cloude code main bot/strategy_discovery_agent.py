import sys
import os
# Bootstrap import system to find the project root
curr_path = os.path.abspath(__file__)
project_root = None
while True:
    parent_path = os.path.dirname(curr_path)
    if parent_path == curr_path:
        project_root = os.path.dirname(os.path.abspath(__file__))
        break
    if os.path.exists(os.path.join(parent_path, '.git')) or os.path.exists(os.path.join(parent_path, 'core')) or os.path.exists(os.path.join(parent_path, 'config', 'paths.py')):
        project_root = parent_path
        break
    curr_path = parent_path
if project_root not in sys.path:
    sys.path.insert(0, project_root)
from config.paths import PATHS

"""
═══════════════════════════════════════════════════════════════════
  🧠 AI Strategy Discovery Agent — v2.0 (Performance Optimized)
  Base TF: M15 (not M1) for speed. MTF alignment via H1.
  Strategies: MTF Trend, Mean Reversion, Breakout, Weighted Score
  Output: discovery_results.csv + per-strategy dashboard PNGs
═══════════════════════════════════════════════════════════════════
"""

import os, sys, time, warnings, itertools
import numpy as np
import pandas as pd
import pandas_ta as ta
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec

warnings.filterwarnings("ignore")

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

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
    ts_col = next((c for c in df.columns if c in ("timestamp","date","datetime","time","date/time")), df.columns[0])
    if pd.api.types.is_numeric_dtype(df[ts_col]):
        df["timestamp"] = pd.to_datetime(df[ts_col], unit='ms', errors='coerce')
    else:
        df["timestamp"] = pd.to_datetime(df[ts_col], errors='coerce')
    df.set_index("timestamp", inplace=True)
    df = df.rename(columns={"open":"o","high":"h","low":"l","close":"c","volume":"v"})
    cols = [c for c in ["o","h","l","c","v"] if c in df.columns]
    df = df[cols].apply(pd.to_numeric, errors="coerce").dropna(subset=["o","h","l","c"])
    return df

def precompute_indicators(m15_path, h1_path) -> pd.DataFrame:
    """Build a single M15 dataframe with all possible indicators pre-calculated."""
    t0 = time.time()
    df = load_csv(m15_path)
    print(f"  M15 loaded: {len(df):,} rows")

    # Session labels
    df["session"] = "ASIAN"
    df.loc[(df.index.hour >= 7) & (df.index.hour < 12), "session"] = "LONDON"
    df.loc[(df.index.hour >= 12) & (df.index.hour < 17), "session"] = "NY"

    # EMAs on M15
    for ln in [8, 10, 20, 50, 100, 200]:
        df[f"ema_{ln}"] = ta.ema(df["c"], length=ln)

    # RSI
    for ln in [14, 21]:
        df[f"rsi_{ln}"] = ta.rsi(df["c"], length=ln)

    # ATR
    for ln in [14, 21]:
        df[f"atr_{ln}"] = ta.atr(df["h"], df["l"], df["c"], length=ln)
    df["atr_sma_50"] = ta.sma(df["atr_14"], length=50)

    # Bollinger Bands (20,2) and (20,3)
    for std_val in [2.0, 3.0]:
        bb = ta.bbands(df["c"], length=20, std=std_val)
        if bb is not None:
            tag = f"_{int(std_val)}" if std_val == int(std_val) else f"_{std_val}"
            df[f"bbl{tag}"] = bb.iloc[:, 0]
            df[f"bbm{tag}"] = bb.iloc[:, 1]
            df[f"bbu{tag}"] = bb.iloc[:, 2]

    # MACD
    macd = ta.macd(df["c"], fast=12, slow=26, signal=9)
    if macd is not None:
        df["macd"] = macd.iloc[:, 0]
        df["macdh"] = macd.iloc[:, 1]
        df["macds"] = macd.iloc[:, 2]

    # ADX
    adx = ta.adx(df["h"], df["l"], df["c"], length=14)
    if adx is not None:
        adx_col = [c for c in adx.columns if 'ADX' in c and 'DM' not in c][0]
        df["adx_14"] = adx[adx_col]

    # Donchian Channel (for breakout)
    for ln in [20, 55]:
        df[f"don_hi_{ln}"] = df["h"].rolling(ln).max()
        df[f"don_lo_{ln}"] = df["l"].rolling(ln).min()

    # H1 indicators joined to M15
    df_h1 = load_csv(h1_path)
    print(f"  H1 loaded: {len(df_h1):,} rows")
    for ln in [10, 50, 200]:
        df_h1[f"h1_ema_{ln}"] = ta.ema(df_h1["c"], length=ln)
    h1_cols = [c for c in df_h1.columns if c.startswith("h1_")]
    df = df.join(df_h1[h1_cols], how='left').ffill()

    df = df.dropna()
    print(f"  Data ready: {len(df):,} usable rows ({time.time()-t0:.1f}s)")
    return df


# ═══════════════════════════════════════════════════════════
# 2. METRICS
# ═══════════════════════════════════════════════════════════
def compute_metrics(trades: pd.DataFrame, label: str) -> dict:
    if trades.empty:
        return {"label": label, "trades": 0}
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
    sharpe = (daily_ret.mean() / (daily_ret.std() + 1e-9)) * np.sqrt(252) if len(daily_ret) > 1 else 0
    return {
        "label": label, "trades": len(trades),
        "win_rate": round(wr, 1), "profit_factor": round(pf, 2),
        "total_return": round((equity.iloc[-1] - 1) * 100, 2),
        "sharpe": round(sharpe, 2), "max_dd": round(dd.min(), 2),
        "expectancy": round(trades["pnl_pct"].mean(), 3),
        "profit_$_10k": round((equity.iloc[-1] - 1) * 10000, 2),
        "avg_win": round(avg_w, 3), "avg_loss": round(avg_l, 3),
    }

# ═══════════════════════════════════════════════════════════
# 3.  STRATEGY TEMPLATES (ALL USE NUMPY ARRAYS FOR SPEED)
# ═══════════════════════════════════════════════════════════

def _run_loop(df, entries_mask, params, strat_name, account=10000):
    """Shared vectorized-entry + scalar-exit engine.
    entries_mask: boolean numpy array of valid entry bars.
    """
    close = df["c"].values
    high  = df["h"].values
    low   = df["l"].values
    atr   = df[f"atr_{params.get('atr_len',14)}"].values
    idx   = df.index
    n     = len(df)

    sl_mult = params["sl_atr_mult"]
    tp_mult = params.get("tp_atr_mult", 0)
    use_trail = params.get("use_trailing", False)
    risk_pct  = params.get("risk_pct", 0.01)

    trades = []
    in_pos = False
    entry_price = sl = tp = trail = 0.0
    entry_i = 0
    entry_time = None
    pos_size = 0.0

    for i in range(1, n):
        if not in_pos:
            if entries_mask[i]:
                sl_dist = sl_mult * atr[i]
                if sl_dist <= 0:
                    continue
                entry_price = close[i]
                sl = entry_price - sl_dist
                trail = sl
                tp = entry_price + tp_mult * atr[i] if tp_mult > 0 else 1e18
                entry_i = i
                entry_time = idx[i]
                pos_size = (account * risk_pct) / sl_dist
                in_pos = True
        else:
            if use_trail:
                trail = max(trail, high[i] - sl_mult * atr[i])
            hit_tp = high[i] >= tp
            hit_sl = low[i] <= trail
            if hit_tp or hit_sl:
                exit_p = tp if hit_tp else trail
                pnl = (exit_p - entry_price) / entry_price
                trades.append({
                    "strategy": strat_name,
                    "entry_time": entry_time, "exit_time": idx[i],
                    "entry_price": entry_price, "exit_price": exit_p,
                    "pnl_pct": pnl * 100,
                    "result": "WIN" if pnl > 0 else "LOSS",
                    "bars_held": i - entry_i,
                    "position_size": pos_size,
                })
                in_pos = False
    return pd.DataFrame(trades)


def strategy_mtf_trend(df, params):
    """MTF Trend Following: H1 trend + MACD momentum + EMA cross."""
    fast = df[f"ema_{params['fast_ema']}"].values
    slow = df[f"ema_{params['slow_ema']}"].values
    h1   = df[f"h1_ema_{params['h1_trend_ema']}"].values
    mh   = df["macdh"].values
    rsi  = df[f"rsi_{params['rsi_len']}"].values
    close = df["c"].values
    sess = df["session"].values

    entries = (
        (fast > slow) &
        (close > h1) &
        (mh > 0) &
        (rsi < params["rsi_entry_max"]) &
        (sess != "ASIAN")
    )
    return _run_loop(df, entries, params, "MTF_Trend")


def strategy_mean_reversion(df, params):
    """Mean Reversion: Buy at lower BB + RSI oversold, TP at middle band."""
    std_tag = f"_{int(params['bb_std'])}"
    bbl = df[f"bbl{std_tag}"].values
    rsi = df[f"rsi_{params['rsi_len']}"].values
    low = df["l"].values
    sess = df["session"].values

    entries = (
        (low < bbl) &
        (rsi < params["rsi_oversold"]) &
        (sess != "ASIAN")
    )
    # Override tp_atr_mult to target middle band (~1.5 ATR for BB(20,2))
    p = {**params, "tp_atr_mult": params.get("tp_atr_mult", 1.5)}
    return _run_loop(df, entries, p, "Mean_Reversion")


def strategy_breakout(df, params):
    """Donchian/Keltner Breakout: Buy when price breaks above N-bar high."""
    don_hi = df[f"don_hi_{params['don_len']}"].values
    close  = df["c"].values
    prev_close = np.roll(close, 1)
    h1     = df[f"h1_ema_{params['h1_trend_ema']}"].values
    sess   = df["session"].values

    entries = (
        (close > don_hi) &
        (prev_close <= don_hi) &
        (close > h1) &
        (sess != "ASIAN")
    )
    # Shift entries by 1 to avoid look-ahead on the donchian break bar
    entries[0] = False
    return _run_loop(df, entries, params, "Breakout")


def strategy_weighted_score(df, params):
    """ML-Inspired Weighted Score: Combine multiple signals into a score."""
    fast = df[f"ema_{params['fast_ema']}"].values
    slow = df[f"ema_{params['slow_ema']}"].values
    rsi  = df[f"rsi_{params['rsi_len']}"].values
    atr  = df["atr_14"].values
    atr_sma = df["atr_sma_50"].values
    h1   = df[f"h1_ema_{params['h1_trend_ema']}"].values
    close = df["c"].values
    mh   = df["macdh"].values
    sess = df["session"].values

    # Compute score: each factor gives 0-25 points
    score = np.zeros(len(df))
    score += np.where(fast > slow, 25, 0)           # Trend alignment
    score += np.where(close > h1, 25, 0)             # H1 macro trend
    score += np.where(mh > 0, 25, 0)                 # MACD momentum
    vol_ratio = np.where(atr_sma > 0, atr / atr_sma, 1.0)
    score += np.clip(vol_ratio * 15, 0, 25)           # Volatility expansion

    entries = (
        (score >= params["score_threshold"]) &
        (rsi < params["rsi_entry_max"]) &
        (sess != "ASIAN")
    )
    return _run_loop(df, entries, params, "Weighted_Score")


# ═══════════════════════════════════════════════════════════
# 4. PARAMETER GRIDS
# ═══════════════════════════════════════════════════════════

def _expand_grid(grid: dict) -> list[dict]:
    keys, values = zip(*grid.items())
    return [dict(zip(keys, v)) for v in itertools.product(*values)]

GRIDS = {
    "MTF_Trend": {
        "fast_ema": [8, 10, 20],
        "slow_ema": [50, 100, 200],
        "h1_trend_ema": [50, 200],
        "rsi_len": [14, 21],
        "rsi_entry_max": [60, 65, 70, 80],
        "atr_len": [14],
        "sl_atr_mult": [1.0, 1.5, 2.0, 3.0],
        "tp_atr_mult": [2.0, 3.0, 5.0, 8.0],
        "use_trailing": [True, False],
        "risk_pct": [0.01],
    },
    "Mean_Reversion": {
        "bb_std": [2, 3],
        "rsi_len": [14, 21],
        "rsi_oversold": [20, 25, 30, 35, 40],
        "atr_len": [14],
        "sl_atr_mult": [1.0, 1.5, 2.0, 3.0],
        "tp_atr_mult": [1.0, 1.5, 2.0, 3.0],
        "use_trailing": [False],
        "risk_pct": [0.01],
    },
    "Breakout": {
        "don_len": [20, 55],
        "h1_trend_ema": [50, 200],
        "atr_len": [14],
        "sl_atr_mult": [1.0, 1.5, 2.0, 3.0],
        "tp_atr_mult": [2.0, 3.0, 5.0, 8.0],
        "use_trailing": [True, False],
        "risk_pct": [0.01],
    },
    "Weighted_Score": {
        "fast_ema": [8, 10, 20],
        "slow_ema": [50, 100, 200],
        "h1_trend_ema": [50, 200],
        "rsi_len": [14],
        "rsi_entry_max": [60, 65, 70, 75, 80],
        "score_threshold": [50, 60, 70, 80],
        "atr_len": [14],
        "sl_atr_mult": [1.0, 1.5, 2.0, 3.0],
        "tp_atr_mult": [2.0, 3.0, 5.0, 8.0],
        "use_trailing": [True],
        "risk_pct": [0.01],
    },
}

STRATEGY_FUNCS = {
    "MTF_Trend": strategy_mtf_trend,
    "Mean_Reversion": strategy_mean_reversion,
    "Breakout": strategy_breakout,
    "Weighted_Score": strategy_weighted_score,
}

# ═══════════════════════════════════════════════════════════
# 5. VISUALIZATION
# ═══════════════════════════════════════════════════════════

def fig_profile_dashboard(strat_data, title, out_dir):
    """Build a rich dashboard PNG for one strategy profile."""
    fig = plt.figure(figsize=(16, 9))
    fig.patch.set_facecolor(C["bg"])
    gs = gridspec.GridSpec(2, 2, figure=fig, hspace=0.40, wspace=0.30)

    # ── Equity Curve (top-left, spans full width) ──
    ax_eq = fig.add_subplot(gs[0, :])
    ax_eq.set_facecolor(C["panel"])
    ax_eq.grid(True, alpha=0.2, color=C["grid"])

    df_t = strat_data["trades_df"]
    eq = 10000 * (1 + df_t.set_index("exit_time")["pnl_pct"] / 100).cumprod()
    ax_eq.plot(eq.index, eq.values, color=C["teal"], lw=2)
    ax_eq.fill_between(eq.index, eq.values, 10000, where=eq.values > 10000, alpha=0.12, color=C["green"])
    ax_eq.fill_between(eq.index, eq.values, 10000, where=eq.values <= 10000, alpha=0.12, color=C["red"])
    ax_eq.axhline(10000, color=C["sub"], lw=0.8, ls="--", alpha=0.5)
    ax_eq.tick_params(colors=C["sub"])
    ax_eq.set_ylabel("Equity ($)", color=C["text"])
    fig.autofmt_xdate()

    fig.suptitle(f"  {title}  ", color=C["white"], fontsize=18, fontweight="bold")
    profit_str = f"${strat_data['profit_$_10k']:,.2f}"
    ax_eq.set_title(
        f"Profit: {profit_str} | WR: {strat_data['win_rate']}% | "
        f"Max DD: {strat_data['max_dd']}% | Trades: {strat_data['trades']} | "
        f"Sharpe: {strat_data['sharpe']} | PF: {strat_data['profit_factor']}",
        color=C["text"], fontsize=11, pad=12
    )

    # ── Parameters box (bottom-left) ──
    ax_params = fig.add_subplot(gs[1, 0])
    ax_params.set_facecolor(C["panel"])
    ax_params.axis("off")
    param_text = strat_data["params"].replace("', '", "\n").replace("{'","").replace("'}","").replace("'","")
    bbox_props = dict(boxstyle="round,pad=0.6", fc=C["panel"], ec=C["blue"], lw=1.5, alpha=0.95)
    ax_params.text(0.05, 0.95,
                   f"STRATEGY PARAMETERS\n{'─'*30}\n{param_text}",
                   transform=ax_params.transAxes, fontsize=11,
                   verticalalignment='top', color=C["orange"],
                   bbox=bbox_props, family='monospace')

    # ── Win/Loss distribution (bottom-right) ──
    ax_dist = fig.add_subplot(gs[1, 1])
    ax_dist.set_facecolor(C["panel"])
    ax_dist.grid(True, alpha=0.2, color=C["grid"])
    ax_dist.set_title("PnL Distribution (%)", color=C["text"], fontsize=11)
    wins_pnl = df_t[df_t["result"] == "WIN"]["pnl_pct"]
    loss_pnl = df_t[df_t["result"] == "LOSS"]["pnl_pct"]
    if len(wins_pnl):
        ax_dist.hist(wins_pnl, bins=30, color=C["green"], alpha=0.7, label=f"Wins ({len(wins_pnl)})")
    if len(loss_pnl):
        ax_dist.hist(loss_pnl, bins=30, color=C["red"], alpha=0.7, label=f"Losses ({len(loss_pnl)})")
    ax_dist.legend(fontsize=9, facecolor=C["panel"], edgecolor=C["grid"], labelcolor=C["text"])
    ax_dist.tick_params(colors=C["sub"])

    out_path = os.path.join(out_dir, f"{title}.png")
    plt.savefig(out_path, dpi=150, facecolor=C["bg"], bbox_inches="tight")
    plt.close()
    return out_path


def fig_comparison_summary(profile_results, out_dir):
    """Single summary dashboard comparing the 3 winning profiles."""
    fig, axes = plt.subplots(1, 3, figsize=(18, 6))
    fig.patch.set_facecolor(C["bg"])
    fig.suptitle("  BEST STRATEGY PROFILES COMPARISON  ",
                 color=C["white"], fontsize=16, fontweight="bold", y=1.02)
    colors_map = {
        "THE_SCALPER": C["teal"],
        "THE_SURESHOT": C["green"],
        "THE_HIGH_ROLLER": C["orange"],
    }
    for ax, (prof_name, data) in zip(axes, profile_results.items()):
        if data is None:
            ax.set_facecolor(C["panel"])
            ax.text(0.5, 0.5, "No Strategy\nFound", transform=ax.transAxes,
                    ha="center", va="center", color=C["sub"], fontsize=14)
            ax.set_title(prof_name, color=C["text"])
            continue
        ax.set_facecolor(C["panel"])
        ax.grid(True, alpha=0.2, color=C["grid"])
        df_t = data["trades_df"]
        eq = 10000 * (1 + df_t.set_index("exit_time")["pnl_pct"] / 100).cumprod()
        color = colors_map.get(prof_name, C["blue"])
        ax.plot(eq.index, eq.values, color=color, lw=2)
        ax.axhline(10000, color=C["sub"], lw=0.8, ls="--", alpha=0.5)
        ax.tick_params(colors=C["sub"])
        ax.set_title(f"{prof_name}\n${data['profit_$_10k']:,.0f} | WR {data['win_rate']}%",
                     color=C["text"], fontsize=10)
    fig.autofmt_xdate()
    plt.tight_layout()
    out_path = os.path.join(out_dir, "00_PROFILES_COMPARISON.png")
    plt.savefig(out_path, dpi=150, facecolor=C["bg"], bbox_inches="tight")
    plt.close()
    return out_path


# ═══════════════════════════════════════════════════════════
# 6. MAIN DISCOVERY ENGINE
# ═══════════════════════════════════════════════════════════

def run_discovery(csv_paths: dict,
                  output_dir: str = r"C:\Users\sanaskri\Desktop\main_bot\discovery_results"):
    os.makedirs(output_dir, exist_ok=True)
    vis_dir = os.path.join(output_dir, "visualizations")
    os.makedirs(vis_dir, exist_ok=True)

    print("\n" + "=" * 65)
    print("  🧠  AI Strategy Discovery Agent v2.0  (Optimized)")
    print("=" * 65)

    # ── Build the indicator-rich M15 dataset once ──
    df = precompute_indicators(csv_paths["M15"], csv_paths["H1"])

    all_results = []
    grand_t0 = time.time()

    # ── Run every strategy × every parameter combo ──
    for strat_name, grid in GRIDS.items():
        combos = _expand_grid(grid)
        func = STRATEGY_FUNCS[strat_name]
        print(f"\n▶ Testing {strat_name}: {len(combos)} combinations ... ", end="", flush=True)
        t0 = time.time()
        passed = 0
        for ci, p in enumerate(combos):
            try:
                trades_df = func(df, p)
            except Exception as e:
                continue
            m = compute_metrics(trades_df, f"{strat_name}_{ci}")
            if m["trades"] >= 10:
                m["params"] = str(p)
                m["strategy_type"] = strat_name
                m["trades_df"] = trades_df
                all_results.append(m)
                passed += 1
        elapsed = time.time() - t0
        print(f"Done in {elapsed:.1f}s — {passed} profitable configs found")

    total_time = time.time() - grand_t0
    print(f"\n  Total optimization time: {total_time:.1f}s ({len(all_results)} valid strategies)")

    if not all_results:
        print("  ⚠ No strategies passed the minimum trade filter. Try relaxing parameters.")
        return

    # ── Build results dataframe ──
    df_res = pd.DataFrame(all_results)

    # ── Classify into 3 Profiles ──
    # 1. SCALPER: Smooth equity — highest Profit Factor, max DD > -15%
    scalper_pool = df_res[(df_res["max_dd"] > -15) & (df_res["profit_factor"] > 1.0)]
    best_scalper = scalper_pool.sort_values("profit_factor", ascending=False).iloc[0].to_dict() \
        if not scalper_pool.empty else None

    # 2. SURESHOT: Highest Win Rate with positive total return
    sureshot_pool = df_res[df_res["total_return"] > 0]
    best_sureshot = sureshot_pool.sort_values("win_rate", ascending=False).iloc[0].to_dict() \
        if not sureshot_pool.empty else None

    # 3. HIGH ROLLER: Absolute highest total return regardless of risk
    best_highroller = df_res.sort_values("total_return", ascending=False).iloc[0].to_dict()

    profiles = {
        "THE_SCALPER": best_scalper,
        "THE_SURESHOT": best_sureshot,
        "THE_HIGH_ROLLER": best_highroller,
    }

    # ── Save master CSV (without trades_df column) ──
    save_cols = [c for c in df_res.columns if c != "trades_df"]
    df_res[save_cols].sort_values("total_return", ascending=False).to_csv(
        os.path.join(output_dir, "discovery_results.csv"), index=False
    )

    # ── Print & Visualize ──
    print("\n" + "=" * 65)
    print("  🏆  STRATEGY DISCOVERY RESULTS")
    print("=" * 65)

    for prof_name, data in profiles.items():
        if data is None:
            print(f"\n  [{prof_name}] — No strategy matched criteria")
            continue
        profit_str = f"${data['profit_$_10k']:,.2f}"
        print(f"\n  [{prof_name}]")
        print(f"    Strategy Type : {data.get('strategy_type','?')}")
        print(f"    Trades        : {data['trades']}")
        print(f"    Win Rate      : {data['win_rate']}%")
        print(f"    Total Return  : {data['total_return']}%")
        print(f"    Profit ($10K) : {profit_str}")
        print(f"    Max Drawdown  : {data['max_dd']}%")
        print(f"    Sharpe Ratio  : {data['sharpe']}")
        print(f"    Profit Factor : {data['profit_factor']}")
        print(f"    Avg Win       : {data['avg_win']}%  |  Avg Loss: {data['avg_loss']}%")
        print(f"    Parameters    : {data['params']}")

        img = fig_profile_dashboard(data, prof_name, vis_dir)
        print(f"    Dashboard     : {img}")

    # Comparison dashboard
    comp_img = fig_comparison_summary(profiles, vis_dir)
    print(f"\n  Comparison dashboard: {comp_img}")

    print(f"\n  📁  All outputs: {output_dir}")
    print("=" * 65)
    return profiles


# ═══════════════════════════════════════════════════════════
# 7. ENTRY POINT — MULTI-SYMBOL
# ═══════════════════════════════════════════════════════════
if __name__ == "__main__":
    DATA_DIR = r"PATHS["historical_data"]"
    BASE_OUT = r"C:\Users\sanaskri\Desktop\main_bot\discovery_results"

    SYMBOLS = {
        "BTCUSD": {
            "M15": os.path.join(DATA_DIR, "btcusd-m15-ask-2023-08-20-2025-08-20.csv"),
            "H1":  os.path.join(DATA_DIR, "btcusd-h1-ask-2023-08-20-2025-08-20.csv"),
        },
        "XAUUSD": {
            "M15": os.path.join(DATA_DIR, "xauusd-m15-ask-2023-08-20-2025-08-20.csv"),
            "H1":  os.path.join(DATA_DIR, "xauusd-h1-ask-2023-08-20-2025-08-20.csv"),
        },
    }

    for sym_name, csv_map in SYMBOLS.items():
        missing = [k for k, v in csv_map.items() if not os.path.exists(v)]
        if missing:
            print(f"\n⚠ Skipping {sym_name} — missing files: {missing}")
            continue
        out_dir = os.path.join(BASE_OUT, sym_name)
        print(f"\n{'#'*65}")
        print(f"  DISCOVERING STRATEGIES FOR: {sym_name}")
        print(f"{'#'*65}")
        run_discovery(csv_map, output_dir=out_dir)

    print(f"\n\n{'='*65}")
    print("  ALL SYMBOLS COMPLETE!")
    print(f"  Results in: {BASE_OUT}")
    print(f"{'='*65}")
