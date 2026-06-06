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
============================================================
  RTC Model Backtesting Engine  v3.0
  ─────────────────────────────────────────────────────────
  PATTERN LAW (discovery defaults, never override silently):
    slow_ema      = 100
    sl_atr_mult   = 1.5
    tp_atr_mult   = 5.0
    use_trailing  = False

  ACTIVE PROFILES  (RTC Smart Money Model)
  ─────────────────────────────────────────
  #0005  XAUUSD_RTC_Model
         HTF : M5  (structure + bearish/bullish FVG detection)
         LTF : M1  (opposing FVG + inversion candle trigger)
         Sessions : London 02:30-04:00 UTC | NY AM 09:30-11:00 UTC
         Risk : 1% per trade | SL = inversion candle high/low
         TP  : 2R fixed mechanical | Break-Even moves SL at 1R

  #0006  BTCUSD_RTC_Model
         HTF : M5  (structure + bearish/bullish FVG detection)
         LTF : M1  (opposing FVG + inversion candle trigger)
         Sessions : London 02:30-04:00 UTC | NY AM 09:30-11:00 UTC
         Risk : 1% per trade | SL = inversion candle high/low
         TP  : 2R fixed mechanical | Break-Even moves SL at 1R

  TESTS
  ─────
  Full backtest  + 70/30 Walk-Forward for every profile
  Outputs: trade_log.csv, equity PNG, dashboard PNG,
           walk_forward PNG, study_walkthrough.txt
============================================================
"""

import os, sys, warnings, datetime
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import pandas_ta as ta

warnings.filterwarnings("ignore")

# ── Colour palette ─────────────────────────────────────────
C = {
    "bg": "#0d1117", "panel": "#161b22", "sub": "#8b949e",
    "text": "#c9d1d9", "grid": "#30363d", "green": "#2ea043",
    "red": "#f85149", "blue": "#58a6ff", "orange": "#db6d28",
    "yellow": "#d29922", "white": "#ffffff", "teal": "#2dd4bf",
    "purple": "#bc8cff"
}

# ── Pattern-Law defaults ───────────────────────────────────
PATTERN_LAW = dict(slow_ema=100, sl_atr_mult=1.5, tp_atr_mult=5.0, use_trailing=False)

# ═══════════════════════════════════════════════════════════
# 1.  DATA LAYER
# ═══════════════════════════════════════════════════════════
def load_csv(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    ts_col = next(
        (c for c in df.columns if c in ("timestamp", "date", "datetime", "time", "date/time")),
        df.columns[0]
    )
    if pd.api.types.is_numeric_dtype(df[ts_col]):
        df["timestamp"] = pd.to_datetime(df[ts_col], unit='ms', errors='coerce')
    else:
        df["timestamp"] = pd.to_datetime(df[ts_col], errors='coerce')
    df.set_index("timestamp", inplace=True)
    df = df.rename(columns={"open": "o", "high": "h", "low": "l", "close": "c", "volume": "v"})
    keep = [c for c in ["o", "h", "l", "c", "v"] if c in df.columns]
    df = df[keep].apply(pd.to_numeric, errors="coerce").dropna(subset=["o", "h", "l", "c"])
    return df

def label_sessions(df: pd.DataFrame) -> pd.DataFrame:
    """Tag each bar with its trading session (UTC hours)."""
    df = df.copy()
    df["session"] = "ASIAN"
    df.loc[(df.index.hour >= 7)  & (df.index.hour < 12), "session"] = "LONDON"
    df.loc[(df.index.hour >= 12) & (df.index.hour < 17), "session"] = "NY"
    return df

# 2B.  ANTI-GRAVITY MASTER MODEL  –  DATA BUILDER
# ═══════════════════════════════════════════════════════════
def build_ag_data(main_path: str, h4_path: str = None, dxy_path: str = None) -> pd.DataFrame:
    df = load_csv(main_path)
    df = label_sessions(df)
    
    # -- Universal Indicators --
    df['atr'] = ta.atr(df['h'], df['l'], df['c'], length=14)
    df['atr100'] = ta.atr(df['h'], df['l'], df['c'], length=100)
    
    adx_df = ta.adx(df['h'], df['l'], df['c'], length=14)
    if adx_df is not None:
        df = df.join(adx_df)
        # Rename the ADX column (e.g. ADX_14 -> adx)
        adx_cols = [col for col in df.columns if 'ADX_' in str(col)]
        if adx_cols:
            df = df.rename(columns={adx_cols[0]: 'adx'})
        else:
            df['adx'] = np.nan
    else:
        df['adx'] = np.nan
    
    df['rsi2'] = ta.rsi(df['c'], length=2)
    df['ema_200'] = ta.ema(df['c'], length=200)
    
    # ── VBO (Strategy 1) Squeeze Mechanics ──
    bb = ta.bbands(df['c'], length=20, std=2.0)
    if bb is not None:
        df['bb_upper'] = bb[bb.columns[2]]
        df['bb_lower'] = bb[bb.columns[0]]
    else:
        df['bb_upper'] = np.nan; df['bb_lower'] = np.nan
        
    kc = ta.kc(df['h'], df['l'], df['c'], length=20, scalar=1.5)
    if kc is not None:
        df['kc_upper'] = kc[kc.columns[2]]
        df['kc_lower'] = kc[kc.columns[0]]
    else:
        df['kc_upper'] = np.nan; df['kc_lower'] = np.nan
        
    df['sqz_on'] = (df['bb_upper'] < df['kc_upper']) & (df['bb_lower'] > df['kc_lower'])
    
    sqz_vol = df['v'].where(df['sqz_on'])
    df['sqz_vol_ma'] = sqz_vol.ffill().rolling(10).mean()
    df['vbo_vol_ok'] = df['v'] >= (1.2 * df['sqz_vol_ma'].fillna(0))
    
    # ── MTF Relative Strength (Strategy 2) ──
    if h4_path:
        df_h4 = load_csv(h4_path)
        df_h4['h4_ema_200'] = ta.ema(df_h4['c'], length=200)
        df = df.join(df_h4[['h4_ema_200']], how='left').ffill()
    else:
        df['h4_ema_200'] = df['ema_200'] 
        
    if dxy_path:
        df_dxy = load_csv(dxy_path)
        df_dxy['dxy_ema50'] = ta.ema(df_dxy['c'], length=50)
        df_dxy['dxy_bear'] = df_dxy['c'] < df_dxy['dxy_ema50']
        df_dxy['dxy_bull'] = df_dxy['c'] >= df_dxy['dxy_ema50']
        df = df.join(df_dxy[['dxy_bear', 'dxy_bull']], how='left').ffill()
    else:
        df['dxy_bear'] = True; df['dxy_bull'] = True
        
    # Supply/Demand Zone formation (from 3-step PA)
    df['vol_ma20'] = ta.sma(df['v'], length=20)
    h_c1, l_c1 = df['h'].shift(2), df['l'].shift(2)
    l_c3, h_c3 = df['l'], df['h']
    
    bull_fvg = h_c1 < l_c3
    bear_fvg = l_c1 > h_c3
    vol_spurt = df['v'] > df['vol_ma20']
    atr_c1 = df['atr'].shift(2)
    is_base = (h_c1 - l_c1) <= (1.5 * atr_c1.fillna(method='bfill'))
    
    df['zone_bull'] = bull_fvg & vol_spurt & is_base
    df['zone_bear'] = bear_fvg & vol_spurt & is_base
    df['bull_entry'] = h_c1
    df['bull_sl']    = l_c1 - (df['atr'] * 0.2)
    df['bear_entry'] = l_c1
    df['bear_sl']    = h_c1 + (df['atr'] * 0.2)
    
    return df.dropna(subset=['o', 'h', 'l', 'c', 'ema_200', 'atr', 'atr100', 'adx', 'h4_ema_200', 'kc_upper'])


# ═══════════════════════════════════════════════════════════
# 3.  ANTI-GRAVITY STRATEGY ENGINE
# ═══════════════════════════════════════════════════════════
def run_ag_strategy(
    df: pd.DataFrame,
    *,
    strategy_id: str,
    symbol: str,
    account: float = 10_000.0,
    active_modes: list = ['VBO', 'MTF', 'REVERSION']
) -> pd.DataFrame:
    trades   = []
    equity   = account
    positions = [] 

    zone = None 

    vals = df[['o', 'h', 'l', 'c', 'atr', 'atr100', 'adx', 'rsi2', 'ema_200', 'h4_ema_200', 
               'bb_upper', 'bb_lower', 'sqz_on', 'vbo_vol_ok',
               'dxy_bear', 'dxy_bull', 'zone_bull', 'zone_bear',
               'bull_entry', 'bull_sl', 'bear_entry', 'bear_sl', 'v']].values
    idx = df.index

    COL = {c: i for i, c in enumerate([
        'o', 'h', 'l', 'c', 'atr', 'atr100', 'adx', 'rsi2', 'ema_200', 'h4_ema_200', 
        'bb_upper', 'bb_lower', 'sqz_on', 'vbo_vol_ok',
        'dxy_bear', 'dxy_bull', 'zone_bull', 'zone_bear',
        'bull_entry', 'bull_sl', 'bear_entry', 'bear_sl', 'v'])}
        
    last_sqz = False

    for i in range(2, len(vals)):
        row = vals[i]
        ts  = idx[i]
        o, h, l, c = row[COL['o']], row[COL['h']], row[COL['l']], row[COL['c']]
        sqz_curr = bool(row[COL['sqz_on']])
        
        # ── 1. Update Existing Positions ──
        active_positions = []
        for p in positions:
            
            # --- 0.5R Dynamic Trailing Step ---
            # Max Favorable Excursion tracking
            if p['dir'] == 'LONG':
                mfe_pts = h - p['entry']
                if mfe_pts > p['mfe']: p['mfe'] = mfe_pts
            else:
                mfe_pts = p['entry'] - l
                if mfe_pts > p['mfe']: p['mfe'] = mfe_pts
                
            # For every 1.0R achieved, advance SL permanently by +0.5R
            current_r_multiple = int(p['mfe'] // p['sl_dist'])
            if current_r_multiple > p['highest_r_locked']:
                # Ratchet the SL up 
                added_r = current_r_multiple * 0.5
                p['highest_r_locked'] = current_r_multiple
                
                if p['dir'] == 'LONG':
                    new_sl_val = p['entry'] + (added_r * p['sl_dist'])
                    if new_sl_val > p['sl']: p['sl'] = new_sl_val
                else:
                    new_sl_val = p['entry'] - (added_r * p['sl_dist'])
                    if new_sl_val < p['sl']: p['sl'] = new_sl_val

            # --- Check SL Hit ---
            hit_sl = False; exit_price_sl = None
            if p['dir'] == 'LONG' and l <= p['sl']:
                hit_sl = True; exit_price_sl = p['sl'] if o > p['sl'] else o
            elif p['dir'] == 'SHORT' and h >= p['sl']:
                hit_sl = True; exit_price_sl = p['sl'] if o < p['sl'] else o
                
            # TP1 Processing (MTF logic Partial Out)
            if p['logic'] == 'MTF' and not p['tp1_hit'] and not hit_sl:
                hit_tp1 = False; exit_price_tp1 = None
                if p['dir'] == 'LONG' and h >= p['tp1']: hit_tp1 = True; exit_price_tp1 = p['tp1'] if o < p['tp1'] else o
                elif p['dir'] == 'SHORT' and l <= p['tp1']: hit_tp1 = True; exit_price_tp1 = p['tp1'] if o > p['tp1'] else o
                if hit_tp1:
                    p['tp1_hit'] = True
                    pnl_pts = (exit_price_tp1 - p['entry']) if p['dir'] == 'LONG' else (p['entry'] - exit_price_tp1)
                    p['realized'] += (pnl_pts * p['pos_size'] * 0.5)
            
            # TP2 / MTF Deep Exits
            hit_tp2 = False; exit_price_tp2 = None
            if p['logic'] == 'MTF':
                if p['tp1_hit'] and not hit_sl:
                    if p['dir'] == 'LONG' and h >= p['tp2']: hit_tp2 = True; exit_price_tp2 = p['tp2'] if o < p['tp2'] else o
                    elif p['dir'] == 'SHORT' and l <= p['tp2']: hit_tp2 = True; exit_price_tp2 = p['tp2'] if o > p['tp2'] else o
            else:
                # VBO and REVERSION basic ATR fast-trail on top of the 0.5R ratchet
                trail_pts = 2.0 * row[COL['atr']]
                if p['dir'] == 'LONG':
                    new_sl = c - trail_pts
                    if new_sl > p['sl']: p['sl'] = new_sl
                else:
                    new_sl = c + trail_pts
                    if new_sl < p['sl']: p['sl'] = new_sl
            
            if hit_tp2 or hit_sl:
                # Close the trade
                active_pct = 0.5 if p['tp1_hit'] else 1.0
                if hit_tp2:
                    pnl_pts = (exit_price_tp2 - p['entry']) if p['dir'] == 'LONG' else (p['entry'] - exit_price_tp2)
                    p['realized'] += (pnl_pts * p['pos_size'] * active_pct)
                    final_exit = exit_price_tp2
                else:
                    pnl_pts = (exit_price_sl - p['entry']) if p['dir'] == 'LONG' else (p['entry'] - exit_price_sl)
                    p['realized'] += (pnl_pts * p['pos_size'] * active_pct)
                    final_exit = exit_price_sl
                
                equity += p['realized']
                res_str = 'WIN' if p['realized'] > 0 else ('BE' if p['realized'] == 0 else 'LOSS')
                
                trades.append({
                    'strategy': f"{strategy_id} ({p['logic']})", 'symbol': symbol,
                    'direction': p['dir'], 'entry_time': p['entry_time'], 'exit_time': ts,
                    'entry_price': p['entry'], 'exit_price': final_exit, 'sl_price': p['sl_orig'],
                    'tp_price': p.get('tp2', 0), 'pnl_pct': round((p['realized'] / (p['entry']*p['pos_size']+1e-9))*100, 4),
                    'pnl_dollar': round(p['realized'], 2), 'result': res_str,
                    'session': p['session'], 'bars_held': i - p['entry_idx'],
                    'pos_size': round(p['pos_size'], 6), 'equity_after': round(equity, 2)
                })
            else:
                active_positions.append(p)
                
        positions = active_positions
        
        # ── 2. Time Gating ──
        hr = ts.hour
        in_dead_zone = (21 <= hr <= 23)
        in_reversion_zone = (12 <= hr <= 16)
        
        # MTF Zone Scan
        if 'MTF' in active_modes and not in_dead_zone:
            if zone is not None and (i - zone['bar_idx']) > 50: zone = None
            
            m15_up = c > row[COL['ema_200']]
            m15_dn = c < row[COL['ema_200']]
            h4_up  = c > row[COL['h4_ema_200']]
            h4_dn  = c < row[COL['h4_ema_200']]
            d_bear = bool(row[COL['dxy_bear']])
            d_bull = bool(row[COL['dxy_bull']])
            
            bull_align = m15_up and h4_up and d_bear
            bear_align = m15_dn and h4_dn and d_bull
            
            if row[COL['zone_bull']] and bull_align:
                zone = {'dir': 'LONG', 'entry': row[COL['bull_entry']], 'sl': row[COL['bull_sl']], 'bar_idx': i}
            elif row[COL['zone_bear']] and bear_align:
                zone = {'dir': 'SHORT', 'entry': row[COL['bear_entry']], 'sl': row[COL['bear_sl']], 'bar_idx': i}
                
        # ── 3. Signal Generation ──
        signal_vbo  = None
        signal_rev  = None
        signal_mtf  = None
        
        # -- VBO --
        if 'VBO' in active_modes and not in_dead_zone:
            if last_sqz and not sqz_curr and row[COL['vbo_vol_ok']]:
                # Volatility Exhaustion & Momentum Filters
                if row[COL['atr']] < row[COL['atr100']] and row[COL['adx']] > 25:
                    if c > row[COL['bb_upper']]: signal_vbo = 'LONG'
                    elif c < row[COL['bb_lower']]: signal_vbo = 'SHORT'
                
        # -- REVERSION --
        if 'REVERSION' in active_modes and in_reversion_zone:
            r2 = row[COL['rsi2']]
            em2 = row[COL['ema_200']]
            # EMA 200 Safety Floor: Only take reversions WITH the macro trend
            # LONG reversion only if price is ABOVE EMA 200 (uptrend dip-buy)
            # SHORT reversion only if price is BELOW EMA 200 (downtrend rally-sell)
            if c > em2 and r2 < 10: signal_rev = 'LONG'
            elif c < em2 and r2 > 90: signal_rev = 'SHORT'
            # Reject signals that fight the macro trend (falling knife protection)
            if signal_rev == 'LONG' and c < em2:
                signal_rev = None
            elif signal_rev == 'SHORT' and c > em2:
                signal_rev = None
            
        # -- Strategy Interaction Check --
        if signal_vbo and signal_rev and (signal_vbo != signal_rev):
            signal_vbo = None
            signal_rev = None # Neutrality
            
        # -- MTF Limit Entry --
        z_sl_dist = 0
        if 'MTF' in active_modes and zone is not None and i > zone['bar_idx'] and not in_dead_zone:
            z = zone
            hit_l = z['dir'] == 'LONG' and l <= z['entry']
            hit_s = z['dir'] == 'SHORT' and h >= z['entry']
            if hit_l or hit_s:
                signal_mtf = z['dir']
                z_sl_dist = abs(z['entry'] - z['sl'])
                
        # ── 4. Execution ──
        # Process VBO
        if signal_vbo:
            sl_d = 2.0 * row[COL['atr']]
            if sl_d > 0:
                sz = (max(0, equity) * 0.02) / sl_d
                positions.append({
                    'logic': 'VBO', 'dir': signal_vbo, 'entry': c, 'sl': c-sl_d if signal_vbo=='LONG' else c+sl_d,
                    'sl_orig': c-sl_d if signal_vbo=='LONG' else c+sl_d, 'sl_dist': sl_d, 'pos_size': sz, 'mfe': 0.0, 'highest_r_locked': 0,
                    'entry_time': ts, 'entry_idx': i, 'session': 'VBO', 'tp1_hit': False, 'realized': 0.0
                })

        # Process REVERSION (Quarter-Kelly)
        if signal_rev:
            sl_d = 2.0 * row[COL['atr']]
            if sl_d > 0:
                # Quarter-Kelly: W=0.55, R=1.0 -> 0.10 * 0.25 = 0.025 (~2.5% max risk)
                sz = (max(0, equity) * 0.025) / sl_d
                positions.append({
                    'logic': 'REV', 'dir': signal_rev, 'entry': c, 'sl': c-sl_d if signal_rev=='LONG' else c+sl_d,
                    'sl_orig': c-sl_d if signal_rev=='LONG' else c+sl_d, 'sl_dist': sl_d, 'pos_size': sz, 'mfe': 0.0, 'highest_r_locked': 0,
                    'entry_time': ts, 'entry_idx': i, 'session': 'KELLY', 'tp1_hit': False, 'realized': 0.0
                })
                
        # Process MTF
        if signal_mtf and z_sl_dist > 0:
            sz = (max(0, equity) * 0.02) / z_sl_dist
            en = zone['entry']
            tp1 = en + (2.0*z_sl_dist) if signal_mtf=='LONG' else en - (2.0*z_sl_dist)
            tp2 = en + (3.0*z_sl_dist) if signal_mtf=='LONG' else en - (3.0*z_sl_dist)
            positions.append({
                'logic': 'MTF', 'dir': signal_mtf, 'entry': en, 'sl': zone['sl'], 'sl_orig': zone['sl'],
                'sl_dist': z_sl_dist, 'pos_size': sz, 'entry_time': ts, 'entry_idx': i, 'session': 'MTF', 'mfe': 0.0, 'highest_r_locked': 0,
                'tp1': tp1, 'tp2': tp2, 'tp1_hit': False, 'realized': 0.0
            })
            zone = None

        last_sqz = sqz_curr

    return pd.DataFrame(trades)


# ═══════════════════════════════════════════════════════════
# 4.  WALK-FORWARD SPLIT  (70 / 30)
# ═══════════════════════════════════════════════════════════
def walk_forward_split(df: pd.DataFrame, train_ratio: float = 0.70):
    split = int(len(df) * train_ratio)
    return df.iloc[:split], df.iloc[split:]


# ═══════════════════════════════════════════════════════════
# 5.  METRICS
# ═══════════════════════════════════════════════════════════
def compute_metrics(trades: pd.DataFrame, label: str, initial_equity: float = 10_000.0) -> dict:
    if trades.empty:
        return {"label": label, "trades": 0}

    # Ensure datetime index for resample operations if exit_time is a column
    if "exit_time" in trades.columns and not pd.api.types.is_datetime64_any_dtype(trades["exit_time"]):
        trades["exit_time"] = pd.to_datetime(trades["exit_time"])

    wins = trades[trades["result"] == "WIN"]
    loss = trades[trades["result"] == "LOSS"]

    wr     = len(wins) / len(trades) * 100
    avg_w  = wins["pnl_pct"].mean()  if len(wins)  else 0.0
    avg_l  = abs(loss["pnl_pct"].mean()) if len(loss) else 1.0
    pf     = (len(wins) * avg_w) / (len(loss) * avg_l + 1e-9)

    # Use the engine's actual compounded equity (not naive summation)
    if "equity_after" in trades.columns and not trades["equity_after"].empty:
        eq_curve = trades["equity_after"].reset_index(drop=True)
    else:
        eq_curve = initial_equity + trades["pnl_dollar"].cumsum()
    roll_max  = eq_curve.cummax()
    dd        = (eq_curve - roll_max) / roll_max * 100

    daily_ret = (
        trades.set_index("exit_time")["pnl_pct"]
        .resample("D").sum()
        .dropna()
    )
    sharpe = (daily_ret.mean() / (daily_ret.std() + 1e-9)) * np.sqrt(252)

    monthly_ret = trades.set_index("exit_time")["pnl_dollar"].resample("ME").sum()
    worst_month_val = monthly_ret.min() if not monthly_ret.empty else 0
    worst_month = monthly_ret.idxmin().strftime('%b %Y') if not monthly_ret.empty and pd.notna(monthly_ret.idxmin()) else "N/A"
    
    yearly_ret = trades.set_index("exit_time")["pnl_dollar"].resample("YE").sum()
    best_year_val = yearly_ret.max() if not yearly_ret.empty else 0
    best_year = yearly_ret.idxmax().strftime('%Y') if not yearly_ret.empty and pd.notna(yearly_ret.idxmax()) else "N/A"

    total_return_pct = (eq_curve.iloc[-1] - initial_equity) / initial_equity * 100

    return {
        "label":            label,
        "trades":           len(trades),
        "win_rate":         round(wr, 1),
        "profit_factor":    round(pf, 2),
        "total_return_pct": round(total_return_pct, 2),
        "final_equity":     round(eq_curve.iloc[-1], 2),
        "profit_dollar":    round(eq_curve.iloc[-1] - initial_equity, 2),
        "max_dd_pct":       round(dd.min(), 2),
        "sharpe":           round(sharpe, 2),
        "expectancy_pct":   round(trades["pnl_pct"].mean(), 4),
        "avg_win_pct":      round(avg_w, 4),
        "avg_loss_pct":     round(avg_l, 4),
        "best_year":        best_year,
        "worst_month":      worst_month,
        "trades_df":        trades,
    }


# ═══════════════════════════════════════════════════════════
# 6.  VISUALISATIONS
# ═══════════════════════════════════════════════════════════
def _style_ax(ax):
    ax.set_facecolor(C["panel"])
    ax.tick_params(colors=C["sub"])
    ax.grid(True, alpha=0.2, color=C["grid"])
    for spine in ax.spines.values():
        spine.set_edgecolor(C["grid"])


def fig_equity_curves(results: dict, out_path: str, initial_equity: float = 10_000.0):
    active = {k: v for k, v in results.items() if v.get("trades", 0) > 0}
    if not active:
        return

    n = len(active)
    cols = min(n, 2)
    rows = (n + 1) // 2
    fig, axes = plt.subplots(rows, cols, figsize=(16, 5 * rows), squeeze=False)
    fig.patch.set_facecolor(C["bg"])
    fig.suptitle("📈  Equity Curves  ·  MTF_Trend Profiles",
                 color=C["text"], fontsize=13, fontweight="bold", y=1.01)

    palette = [C["blue"], C["orange"], C["teal"], C["purple"], C["green"]]

    for idx, (key, m) in enumerate(active.items()):
        ax     = axes[idx // cols][idx % cols]
        trades = m.get("trades_df")
        color  = palette[idx % len(palette)]

        if trades is None or trades.empty:
            ax.set_visible(False)
            continue

        _style_ax(ax)
        # Use actual compounded equity from the engine (not naive summation)
        if "equity_after" in trades.columns and not trades["equity_after"].empty:
            eq = trades.set_index("exit_time")["equity_after"]
        else:
            eq = initial_equity + trades.set_index("exit_time")["pnl_dollar"].cumsum()
        roll_max = eq.cummax()

        ax.plot(eq.index, eq.values, color=color, lw=1.6, label="Equity")
        ax.fill_between(eq.index, eq.values, roll_max.values,
                        where=eq < roll_max, alpha=0.18, color=C["red"])
        ax.axhline(initial_equity, color=C["sub"], lw=0.8, ls="--")
        ax.set_title(
            f"{key}\n"
            f"WR={m['win_rate']}%  PF={m['profit_factor']}  "
            f"Ret={m['total_return_pct']}%  DD={m['max_dd_pct']}%",
            color=C["text"], fontsize=9
        )
        ax.legend(fontsize=7, facecolor=C["panel"], edgecolor=C["grid"], labelcolor=C["text"])
        plt.setp(ax.xaxis.get_majorticklabels(), rotation=28, ha="right", fontsize=7)

    # hide unused axes
    for idx in range(len(active), rows * cols):
        axes[idx // cols][idx % cols].set_visible(False)

    plt.tight_layout()
    plt.savefig(out_path, dpi=150, facecolor=C["bg"], bbox_inches="tight")
    plt.close()


def fig_walk_forward(wf_results: dict, out_path: str, initial_equity: float = 10_000.0):
    """
    For each profile show IS (in-sample/train) and OOS (out-of-sample/test)
    equity on the same subplot.
    """
    if not wf_results:
        return

    n    = len(wf_results)
    fig, axes = plt.subplots(1, n, figsize=(9 * n, 5), squeeze=False)
    fig.patch.set_facecolor(C["bg"])
    fig.suptitle("🔍  Walk-Forward Validation  ·  70 / 30 Split",
                 color=C["text"], fontsize=13, fontweight="bold")

    for idx, (key, parts) in enumerate(wf_results.items()):
        ax = axes[0][idx]
        _style_ax(ax)

        for phase, color, label in [
            ("IS",  C["blue"],   "In-Sample (70%)"),
            ("OOS", C["orange"], "Out-of-Sample (30%)"),
        ]:
            trades = parts.get(phase, {}).get("trades_df")
            if trades is None or trades.empty:
                continue
            # Use actual compounded equity from the engine (not naive summation)
            if "equity_after" in trades.columns and not trades["equity_after"].empty:
                eq = trades.set_index("exit_time")["equity_after"]
            else:
                eq = initial_equity + trades.set_index("exit_time")["pnl_dollar"].cumsum()
            ax.plot(eq.index, eq.values, color=color, lw=1.6,
                    label=f"{label}  Ret={parts[phase]['total_return_pct']}%")

        ax.axhline(initial_equity, color=C["sub"], lw=0.8, ls="--")
        ax.set_title(key, color=C["text"], fontsize=10)
        ax.legend(fontsize=8, facecolor=C["panel"], edgecolor=C["grid"], labelcolor=C["text"])
        plt.setp(ax.xaxis.get_majorticklabels(), rotation=28, ha="right", fontsize=7)

    plt.tight_layout()
    plt.savefig(out_path, dpi=150, facecolor=C["bg"], bbox_inches="tight")
    plt.close()


def fig_dashboard(results: dict, out_path: str):
    active = {k: v for k, v in results.items() if v.get("trades", 0) > 0}
    if not active:
        return

    fig = plt.figure(figsize=(18, 10))
    fig.patch.set_facecolor(C["bg"])
    gs  = gridspec.GridSpec(2, 2, figure=fig, hspace=0.40, wspace=0.35)
    fig.suptitle("🏆  Executive Dashboard  ·  MTF_Trend  ·  $10 000 Account",
                 color=C["white"], fontsize=14, fontweight="bold")

    # ── metrics table ──────────────────────────────────────
    ax_tbl = fig.add_subplot(gs[0, :])
    ax_tbl.set_facecolor(C["panel"])
    ax_tbl.axis("off")
    hdrs = ["Profile", "Trades", "Sharpe", "Max DD%", "PF", "Best Year", "Worst Mth", "Return%"]
    rows, rcolors = [], []
    for k, m in active.items():
        rows.append([
            k[:25], m["trades"],
            m["sharpe"],
            f"{m['max_dd_pct']}%",
            m["profit_factor"],
            m.get("best_year", "N/A"),
            m.get("worst_month", "N/A"),
            f"{m['total_return_pct']}%",
        ])
        bg = "#1a3a1a" if m["total_return_pct"] > 30 else (
             "#3a1a1a" if m["total_return_pct"] < 0  else C["panel"])
        rcolors.append([bg] * len(hdrs))

    if rows:
        tbl = ax_tbl.table(cellText=rows, colLabels=hdrs,
                           cellLoc="center", loc="center", cellColours=rcolors)
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(9)
        tbl.scale(1, 2.2)
        for (r, c), cell in tbl.get_celld().items():
            cell.set_edgecolor(C["grid"])
            cell.set_text_props(color=C["text"])
            if r == 0:
                cell.set_facecolor(C["blue"])
                cell.set_text_props(color=C["white"], fontweight="bold")

    # ── bar: profit ────────────────────────────────────────
    ax_p = fig.add_subplot(gs[1, 0])
    _style_ax(ax_p)
    ax_p.set_title("Profit ($) on $10 000", color=C["text"], fontsize=11)
    keys  = list(active.keys())
    profs = [active[k]["profit_dollar"] for k in keys]
    y     = np.arange(len(keys))
    clrs  = [C["green"] if p > 0 else C["red"] for p in profs]
    ax_p.barh(y, profs, 0.5, color=clrs)
    ax_p.set_yticks(y)
    ax_p.set_yticklabels(keys, fontsize=9)

    # ── bar: win-rate + sharpe annotation ─────────────────
    ax_s = fig.add_subplot(gs[1, 1])
    _style_ax(ax_s)
    ax_s.set_title("Win Rate (%) & Sharpe", color=C["text"], fontsize=11)
    wrs   = [active[k]["win_rate"] for k in keys]
    ax_s.barh(y, wrs, 0.5, color=C["teal"])
    for i, k in enumerate(keys):
        ax_s.text(wrs[i] + 0.5, i,
                  f"Sharpe: {active[k]['sharpe']}",
                  va="center", color=C["text"], fontsize=9)
    ax_s.set_yticks(y)
    ax_s.set_yticklabels(keys, fontsize=9)

    plt.savefig(out_path, dpi=150, facecolor=C["bg"], bbox_inches="tight")
    plt.close()


def fig_risk_distribution(trades: pd.DataFrame, out_path: str, initial_equity: float = 10_000.0, key: str = ""):
    if trades.empty: return
    fig = plt.figure(figsize=(14, 10))
    fig.patch.set_facecolor(C["bg"])
    gs = gridspec.GridSpec(2, 1, figure=fig, hspace=0.35)
    fig.suptitle(f"⚠️ Risk Distribution Views  ·  {key}", color=C["white"], fontsize=14, fontweight="bold")

    # Use actual compounded equity from the engine (not naive summation)
    if "equity_after" in trades.columns and not trades["equity_after"].empty:
        eq = trades.set_index("exit_time")["equity_after"]
    else:
        eq = initial_equity + trades.set_index("exit_time")["pnl_dollar"].cumsum()
    roll_max = eq.cummax()
    dd_curve = (eq - roll_max) / roll_max * 100

    # ── Monthly Max DD ──────────────────────────────
    ax1 = fig.add_subplot(gs[0, 0])
    _style_ax(ax1)
    ax1.set_title("Monthly Worst Drawdown (%)", color=C["text"], fontsize=11)
    # resample by month and get min
    monthly_dd = dd_curve.resample("ME").min()
    colors = [C["red"] if v < -5 else C["orange"] for v in monthly_dd.values]
    ax1.bar(monthly_dd.index, monthly_dd.values, width=20, color=colors, alpha=0.8)
    ax1.set_ylabel("Drawdown %", color=C["sub"])
    ax1.axhline(0, color=C["sub"], lw=0.8)

    # ── Rolling Drawdown Curve ──────────────────────
    ax2 = fig.add_subplot(gs[1, 0])
    _style_ax(ax2)
    ax2.set_title("Rolling Equity vs Drawdown", color=C["text"], fontsize=11)
    
    color_eq = C["blue"]
    color_dd = C["red"]
    
    ax2.plot(eq.index, eq.values, color=color_eq, lw=1.5, label="Equity")
    ax2.set_ylabel("Equity ($)", color=color_eq)
    ax2.tick_params(axis='y', labelcolor=color_eq)
    
    ax2_twin = ax2.twinx()
    ax2_twin.set_ylabel("Drawdown %", color=color_dd)
    ax2_twin.plot(dd_curve.index, dd_curve.values, color=color_dd, lw=1.0, alpha=0.6, label="Drawdown")
    ax2_twin.fill_between(dd_curve.index, dd_curve.values, 0, color=color_dd, alpha=0.15)
    ax2_twin.tick_params(axis='y', labelcolor=color_dd)
    
    plt.savefig(out_path, dpi=150, facecolor=C["bg"], bbox_inches="tight")
    plt.close()


def fig_regime_stability(trades: pd.DataFrame, out_path: str, initial_equity: float = 10_000.0, key: str = ""):
    if trades.empty: return
    fig = plt.figure(figsize=(14, 10))
    fig.patch.set_facecolor(C["bg"])
    gs = gridspec.GridSpec(2, 1, figure=fig, hspace=0.35)
    fig.suptitle(f"⚖️ Regime & Stability Views  ·  {key}", color=C["white"], fontsize=14, fontweight="bold")

    daily_ret = trades.set_index("exit_time")["pnl_pct"].resample("D").sum().fillna(0)
    
    # ── Rolling 3-Month Sharpe ──────────────────────
    ax1 = fig.add_subplot(gs[0, 0])
    _style_ax(ax1)
    ax1.set_title("3-Month Rolling Sharpe Ratio (Annualized)", color=C["text"], fontsize=11)
    
    roll_mean = daily_ret.rolling(90).mean()
    roll_std = daily_ret.rolling(90).std()
    roll_sharpe = (roll_mean / (roll_std + 1e-9)) * np.sqrt(252)
    
    ax1.plot(roll_sharpe.index, roll_sharpe.values, color=C["teal"], lw=1.5)
    ax1.axhline(0, color=C["red"], lw=1.0, ls="--")
    ax1.fill_between(roll_sharpe.index, roll_sharpe.values, 0, where=roll_sharpe>0, alpha=0.2, color=C["teal"])
    ax1.fill_between(roll_sharpe.index, roll_sharpe.values, 0, where=roll_sharpe<0, alpha=0.2, color=C["red"])

    # ── Trade Count & Exposure ──────────────────────
    ax2 = fig.add_subplot(gs[1, 0])
    _style_ax(ax2)
    ax2.set_title("Trade Count per Month", color=C["text"], fontsize=11)
    
    monthly_counts = trades.set_index("exit_time").resample("ME").size()
    ax2.bar(monthly_counts.index, monthly_counts.values, width=20, color=C["purple"], alpha=0.7)
    ax2.set_ylabel("Total Trades", color=C["sub"])
    
    plt.savefig(out_path, dpi=150, facecolor=C["bg"], bbox_inches="tight")
    plt.close()


def fig_return_structure(trades: pd.DataFrame, out_path: str, key: str = ""):
    if trades.empty: return
    fig = plt.figure(figsize=(14, 10))
    fig.patch.set_facecolor(C["bg"])
    gs = gridspec.GridSpec(2, 1, figure=fig, hspace=0.45)
    fig.suptitle(f"📊 Return Structure Views  ·  {key}", color=C["white"], fontsize=14, fontweight="bold")

    t = trades.copy()
    if not isinstance(t.index, pd.DatetimeIndex):
        t["exit_time"] = pd.to_datetime(t["exit_time"])
        t.set_index("exit_time", inplace=True, drop=False)
    
    t["year"] = t.index.year
    t["month"] = t.index.month
    
    # ── Heatmap ─────────────────────────────────────
    ax1 = fig.add_subplot(gs[0, 0])
    _style_ax(ax1)
    ax1.set_title("Monthly Returns Heatmap (PnL %)", color=C["text"], fontsize=11)
    
    hm = t.groupby(["year", "month"])["pnl_pct"].sum().unstack()
    if hm is not None and not hm.empty:
        years = hm.index.tolist()
        months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        
        # Plot heatmap manually
        data = hm.values
        im = ax1.imshow(data, cmap="RdYlGn", aspect="auto", vmin=-10, vmax=10)
        
        ax1.set_xticks(np.arange(12))
        ax1.set_yticks(np.arange(len(years)))
        ax1.set_xticklabels(months, color=C["sub"])
        ax1.set_yticklabels(years, color=C["sub"])
        
        for i in range(len(years)):
            for j in range(12):
                if j < data.shape[1]:
                    val = data[i, j]
                    if not np.isnan(val):
                        c = "black" if -5 < val < 5 else "white"
                        ax1.text(j, i, f"{val:.1f}", ha="center", va="center", color=c, fontsize=8)
    
    # ── Per-Year Boxplot ────────────────────────
    ax2 = fig.add_subplot(gs[1, 0])
    _style_ax(ax2)
    ax2.set_title("Per-Trade Return Distribution by Year", color=C["text"], fontsize=11)
    years = t["year"].unique()
    box_data = [t[t["year"] == y]["pnl_pct"].values for y in years]
    if box_data:
        bp = ax2.boxplot(box_data, vert=False, patch_artist=True, labels=years, flierprops={'markerfacecolor': C['sub'], 'markeredgecolor': C['sub'], 'markersize': 3})
        for box in bp['boxes']:
            box.set_facecolor(C["panel"])
            box.set_edgecolor(C["blue"])
        for median in bp['medians']:
            median.set_color(C["orange"])
            median.set_linewidth(2)
        ax2.axvline(0, color=C["red"], lw=1, ls="--")
        
    plt.savefig(out_path, dpi=150, facecolor=C["bg"], bbox_inches="tight")
    plt.close()


def fig_risk_of_ruin(trades: pd.DataFrame, out_path: str, key: str = ""):
    if trades.empty: return
    fig = plt.figure(figsize=(14, 10))
    fig.patch.set_facecolor(C["bg"])
    gs = gridspec.GridSpec(2, 1, figure=fig, hspace=0.35)
    fig.suptitle(f"💣 Risk of Ruin & Tail Risk  ·  {key}", color=C["white"], fontsize=14, fontweight="bold")

    # ── Consecutive Losses Histogram ────────────────
    ax1 = fig.add_subplot(gs[0, 0])
    _style_ax(ax1)
    ax1.set_title("Frequency of Consecutive Losses", color=C["text"], fontsize=11)
    
    streaks = []
    current_streak = 0
    for res in trades["result"]:
        if res == "LOSS":
            current_streak += 1
        else:
            if current_streak > 0:
                streaks.append(current_streak)
            current_streak = 0
    if current_streak > 0: streaks.append(current_streak)
    
    if streaks:
        bins = np.arange(1, max(streaks) + 2) - 0.5
        counts, x, _ = ax1.hist(streaks, bins=bins, color=C["red"], alpha=0.7, edgecolor=C["bg"])
        ax1.set_xticks(range(1, max(streaks) + 1))
        for idx, count in enumerate(counts):
            if count > 0:
                ax1.text(bins[idx]+0.5, count, str(int(count)), ha="center", va="bottom", color=C["text"], fontsize=9)
                
        ax1.set_xlabel("Consecutive Losses", color=C["sub"])
        ax1.set_ylabel("Frequency", color=C["sub"])

    # ── Worst 10 Trades Table ───────────────────────
    ax2 = fig.add_subplot(gs[1, 0])
    ax2.set_facecolor(C["panel"])
    ax2.axis("off")
    ax2.set_title("The Worst 10 Trades", color=C["text"], fontsize=11, loc="left", pad=10)
    
    worst_trades = trades.sort_values(by="pnl_pct", ascending=True).head(10)
    
    if not worst_trades.empty:
        hdrs = ["Date", "Symbol", "Session", "PnL %", "PnL $", "Duration (Bars)"]
        rows = []
        for _, row in worst_trades.iterrows():
            exit_time_val = row["exit_time"]
            time_str = exit_time_val.strftime('%Y-%m-%d %H:%M') if hasattr(exit_time_val, "strftime") else str(exit_time_val)
            
            rows.append([
                time_str,
                row["symbol"],
                row["session"],
                f"{row['pnl_pct']:.2f}%",
                f"${row['pnl_dollar']:.2f}",
                str(row["bars_held"])
            ])
            
        tbl = ax2.table(cellText=rows, colLabels=hdrs, cellLoc="center", loc="center")
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(10)
        tbl.scale(1, 1.8)
        for (r, c), cell in tbl.get_celld().items():
            cell.set_edgecolor(C["grid"])
            cell.set_text_props(color=C["text"])
            if r == 0:
                cell.set_facecolor(C["red"])
                cell.set_text_props(color=C["white"], fontweight="bold")
            else:
                if c == 3 or c == 4: cell.set_text_props(color=C["red"]) # PnL text red

    plt.savefig(out_path, dpi=150, facecolor=C["bg"], bbox_inches="tight")
    plt.close()


# ═══════════════════════════════════════════════════════════
# 7.  ORCHESTRATOR
# ═══════════════════════════════════════════════════════════
def run_backtest(
    csv_paths: dict = None,
    base_output_dir: str = r"C:\Users\sanaskri\Desktop\main_bot\backtest_outputs",
    initial_equity: float = 10_000.0,
):
    if csv_paths is None:
        csv_paths = {}

    import datetime, os
    now      = datetime.datetime.now()
    run_tag  = now.strftime("%Y-%m-%d/run_%H-%M-%S")
    out_dir  = os.path.join(base_output_dir, run_tag)
    plot_dir = os.path.join(out_dir, "plots")
    os.makedirs(plot_dir, exist_ok=True)

    all_trades  = []
    results     = {}
    wf_results  = {}
    doc         = []

    def log(msg):
        print(msg)
        doc.append(msg)

    log("=" * 62)
    log("  🚀  Anti-Gravity Master Script  v7.0")
    log(f"  Run  : {now.strftime('%Y-%m-%d  %H:%M:%S')}")
    log("=" * 62)
        
    log("\n[Data Sources]")
    for k, v in csv_paths.items():
        log(f"  {k}: {os.path.basename(v)}")

    # ─────────────────────────────────────────────────────
    # PROFILE #0014  ·  BTCUSD Anti-Gravity Master (All 3 Strats)
    # ─────────────────────────────────────────────────────
    pid_print = "BTCUSD_Master_AG_#0014"
    if "BTCUSD_M15" in csv_paths and "BTCUSD_H4" in csv_paths:
        log(f"\n▶  Building data for {pid_print} ...")
        df = build_ag_data(main_path=csv_paths["BTCUSD_M15"], h4_path=csv_paths["BTCUSD_H4"], dxy_path=csv_paths.get("DXY_M15"))

        res_full = run_ag_strategy(df, strategy_id=pid_print, symbol="BTCUSD", account=initial_equity, active_modes=["VBO", "MTF", "REVERSION"])
        if not res_full.empty:
            all_trades.append(res_full)
            m = compute_metrics(res_full, pid_print, initial_equity)
            results[pid_print] = m
            log(f"   ✅ FULL  {len(res_full):4d} trades | Ret={m['total_return_pct']}% | Max DD={m['max_dd_pct']}% | Sharpe={m.get('sharpe_ratio', 'N/A')}")
            df_is, df_oos = walk_forward_split(df, 0.70)
            res_is  = run_ag_strategy(df_is, strategy_id=pid_print+"_IS", symbol="BTCUSD", account=initial_equity)
            res_oos = run_ag_strategy(df_oos, strategy_id=pid_print+"_OOS", symbol="BTCUSD", account=initial_equity)
            wf_results[pid_print] = {"IS": compute_metrics(res_is, pid_print+"_IS", initial_equity), "OOS": compute_metrics(res_oos, pid_print+"_OOS", initial_equity)}
            
    # ─────────────────────────────────────────────────────
    # PROFILE #0015  ·  XAUUSD Anti-Gravity Master (All 3 Strats)
    # ─────────────────────────────────────────────────────
    pid_print = "XAUUSD_Master_AG_#0015"
    if "XAUUSD_M15" in csv_paths and "XAUUSD_H4" in csv_paths:
        log(f"\n▶  Building data for {pid_print} ...")
        df = build_ag_data(main_path=csv_paths["XAUUSD_M15"], h4_path=csv_paths["XAUUSD_H4"], dxy_path=None) # No DXY logic strictly required for Gold

        res_full = run_ag_strategy(df, strategy_id=pid_print, symbol="XAUUSD", account=initial_equity, active_modes=["VBO", "MTF", "REVERSION"])
        if not res_full.empty:
            all_trades.append(res_full)
            m = compute_metrics(res_full, pid_print, initial_equity)
            results[pid_print] = m
            log(f"   ✅ FULL  {len(res_full):4d} trades | Ret={m['total_return_pct']}% | Max DD={m['max_dd_pct']}% | Sharpe={m.get('sharpe_ratio', 'N/A')}")
            df_is, df_oos = walk_forward_split(df, 0.70)
            res_is  = run_ag_strategy(df_is, strategy_id=pid_print+"_IS", symbol="XAUUSD", account=initial_equity)
            res_oos = run_ag_strategy(df_oos, strategy_id=pid_print+"_OOS", symbol="XAUUSD", account=initial_equity)
            wf_results[pid_print] = {"IS": compute_metrics(res_is, pid_print+"_IS", initial_equity), "OOS": compute_metrics(res_oos, pid_print+"_OOS", initial_equity)}


    # ── Charts & Save ──
    if all_trades:
        import pandas as pd
        log_path = os.path.join(plot_dir, "trade_log.csv")
        all_tr_df = pd.concat(all_trades, ignore_index=True)
        all_tr_df.to_csv(log_path, index=False)
        log(f"\n  📋  Trade log  →  {log_path}  ({len(all_tr_df)} trades)")
    
    log("\n  🎨  Generating charts ...")
    eq_path   = os.path.join(plot_dir, "01_global_equity_curves.png")
    wf_path   = os.path.join(plot_dir, "02_global_walk_forward.png")
    dash_path = os.path.join(plot_dir, "03_executive_dashboard.png")
    fig_equity_curves(results, eq_path, initial_equity)
    fig_walk_forward(wf_results, wf_path, initial_equity)
    fig_dashboard(results, dash_path)

    log(f"     01_global_equity_curves.png      →  {eq_path}")
    log(f"     02_global_walk_forward.png       →  {wf_path}")
    log(f"     03_executive_dashboard.png       →  {dash_path}")
    
    log("\n  🧬  Generating specific profile deeper dives ...")
    for key, m in results.items():
        if m.get("trades", 0) > 0:
            trades_df = m["trades_df"]
            prefix = key.split("_#")[0][:15] if "_#" in key else key[:15]
            fig_risk_distribution(trades_df, os.path.join(plot_dir, f"{prefix}_04_risk_distribution.png"), initial_equity, key)
            fig_regime_stability(trades_df, os.path.join(plot_dir, f"{prefix}_05_regime_stability.png"), initial_equity, key)
            fig_return_structure(trades_df, os.path.join(plot_dir, f"{prefix}_06_return_structure.png"), key)
            fig_risk_of_ruin(trades_df, os.path.join(plot_dir, f"{prefix}_07_risk_of_ruin.png"), key)

    doc.append("\n[Strategy Script Logic & Rules]")
    doc.append("  Main Engine: Anti-Gravity Master")
    doc.append("  Core Ruleset:")
    doc.append("    1. Strategy 1 (VBO): Explosive BB+KC squeeze breakouts w/ Volume filters (Squeeze Vol MA 10 * 1.2).")
    doc.append("                         ADX(14) > 25 and ATR(14) < ATR(100) filters added to avoid chop.")
    doc.append("    2. Strategy 2 (MTF): FVG Impulses strictly bound by H4 EMA200, M15 EMA200, and DXY Trend.")
    doc.append("    3. Strategy 3 (Kelly): RSI(2) deep mean reversions constrained to NY/London Overlap (12:00-16:00).")
    doc.append("    4. Sizing Math: VBO/MTF use strictly 2.0% dynamic. Kelly Reversion uses static 2.5% (Quarter-Kelly).")
    doc.append("    5. 0.5R Dynamic Trailing Step active: For every 1.0R reached, Stop Loss moved up permanently by 0.5R.")

    study_path = os.path.join(plot_dir, "study_walkthrough.txt")
    with open(study_path, "w", encoding="utf-8") as f:
        f.write("\n".join(doc))

    log("\n" + "=" * 62)
    log("  ✅  Backtest complete!")
    log(f"  📁  All outputs located inside: {plot_dir}")
    log("=" * 62)
    return results, wf_results


if __name__ == "__main__":
    DATA_DIR = r"PATHS["historical_data"]"
    MY_CSV_FILES = {
        "BTCUSD_M15": os.path.join(DATA_DIR, "btcusd-m15-ask-2023-08-20-2025-08-20.csv"),
        "BTCUSD_H4":  os.path.join(DATA_DIR, "btcusd-h4-ask-2023-08-20-2025-08-20.csv"),
        "DXY_M15":    os.path.join(DATA_DIR, "dollaridxusd-m15-bid-2023-08-20-2025-08-20.csv"),
        "XAUUSD_M15":  os.path.join(DATA_DIR, "xauusd-m15-ask-2023-08-20-2025-08-20.csv"),
        "XAUUSD_H4":   os.path.join(DATA_DIR, "xauusd-h4-ask-2023-08-20-2025-08-20.csv"),
    }
    run_backtest(csv_paths=MY_CSV_FILES, initial_equity=10_000.0)
