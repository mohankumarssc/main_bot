"""
============================================================
  AGENT 5: LIVE EXECUTIVE DASHBOARD VISUALIZER
  ----------------------------------------------------------
  Generates stunning, publication-grade dark-themed executive
  dashboards for all optimized trading strategies, featuring:
    - Glowing neon cyan equity curves
    - Orange-outlined rounded parameter monospace panels
    - Monthly returns heatmap grids
    - Dynamically displays SaaS Risk & Frequency Style profiles
============================================================
"""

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
import json
import glob
import logging
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import matplotlib.dates as mdates

# Avoid any unicode emojis in log formats to prevent Windows cp1252 charmap encoding errors
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("LiveDashboardAgent")

BASE_DIR = project_root
RESULTS_DIR = PATHS["backtest_results"]
CHARTS_DIR = os.path.join(RESULTS_DIR, "charts")
os.makedirs(CHARTS_DIR, exist_ok=True)

# Theme Constants
BG_COLOR      = "#080c10"  # Deep slate-black
PANEL_COLOR   = "#0f141c"  # Premium dark grey
BORDER_COLOR  = "#21262d"  # Faint panel boundary
TEXT_PRIMARY  = "#ffffff"  # Crisp white
TEXT_MUTED    = "#8b949e"  # Cool grey
GRID_COLOR    = "#1b2230"  # Faint blue-grey grid

GLOW_CYAN     = "#2dd4bf"  # Glowing neon teal for equity line
GREEN_WIN     = "#2ea043"  # Deep emerald for wins
RED_LOSS      = "#f85149"  # Hot crimson for losses
ORANGE_WARN   = "#ff9f0a"  # Warn orange for parameters outline

class LiveDashboardAgent:
    def __init__(self):
        pass

    def style_subplot(self, ax, title=""):
        """Applies a premium dark theme to a standard matplotlib axes."""
        ax.set_facecolor(PANEL_COLOR)
        ax.grid(True, linestyle=":", color=GRID_COLOR, alpha=0.6)
        ax.tick_params(colors=TEXT_MUTED, labelsize=9)
        for spine in ax.spines.values():
            spine.set_color(BORDER_COLOR)
            spine.set_linewidth(0.8)
        if title:
            ax.set_title(title, color=TEXT_PRIMARY, fontsize=12, fontweight="bold", pad=12)

    def render_dashboard(self, detail_file: str, out_png: str):
        """Generates the premium dual-pane dark trading dashboard."""
        if not os.path.exists(detail_file):
            logger.error(f"Detailed strategy file {detail_file} not found.")
            return

        with open(detail_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        rule_name    = data["rule_name"]
        symbol       = data["symbol"]
        timeframe    = data["timeframe"]
        direction    = data["direction"]
        metrics      = data["metrics"]
        equity_curve = data["equity_curve"]
        trades_list  = data["trades_list"]
        conditions   = data["conditions"]
        tp_mult      = data["atr_tp_mult"]
        sl_mult      = data["atr_sl_mult"]
        horizon      = data["horizon"]
        
        # SaaS Multi-risk metadata extraction
        style        = data.get("style", "DAY_TRADING")
        risk_level   = data.get("risk_level", "MEDIUM_RISK")

        trades_count = len(trades_list)
        win_rate     = metrics["win_rate"]
        sharpe       = metrics["sharpe_ratio"]
        profit       = metrics["profit_10k"]
        max_dd       = metrics["max_drawdown_pct"]
        pf           = metrics["profit_factor"]
        atr_eff      = metrics["atr_effectiveness_pct"]

        # 1. Initialize Figure
        fig = plt.figure(figsize=(15, 8.5))
        fig.patch.set_facecolor(BG_COLOR)

        # 2. Define Grid Spec
        gs = fig.add_gridspec(2, 2, height_ratios=[1.8, 1.2], hspace=0.32, wspace=0.16)

        ax_equity = fig.add_subplot(gs[0, :])
        ax_params = fig.add_subplot(gs[1, 0])
        ax_hist   = fig.add_subplot(gs[1, 1])

        # -- A. Plot Equity Curve --
        self.style_subplot(ax_equity)

        trade_dates = []
        for t in trades_list:
            try:
                trade_dates.append(pd.to_datetime(t["time"]))
            except:
                trade_dates.append(pd.to_datetime("2024-01-01"))

        if trade_dates:
            start_date = trade_dates[0] - pd.Timedelta(days=1)
            equity_dates = [start_date] + trade_dates
        else:
            equity_dates = pd.date_range(start="2023-08-20", periods=len(equity_curve), freq="D")

        x_dates = np.array(equity_dates)
        y = np.array(equity_curve)

        # Plot equity with glow effect
        ax_equity.plot(x_dates, y, color=GLOW_CYAN, lw=2.2, label="Equity Curve", zorder=3)
        ax_equity.plot(x_dates, y, color=GLOW_CYAN, lw=4.5, alpha=0.2, zorder=2)

        # Fills
        ax_equity.fill_between(x_dates, y, 1000, where=(y > 1000), color=GREEN_WIN, alpha=0.08, zorder=1)
        ax_equity.fill_between(x_dates, y, 1000, where=(y <= 1000), color=RED_LOSS, alpha=0.08, zorder=1)

        ax_equity.axhline(1000, color=TEXT_MUTED, lw=0.8, ls="--", alpha=0.4, zorder=1)
        ax_equity.set_ylabel("Equity ($)", color=TEXT_PRIMARY, fontsize=10, labelpad=8)
        
        ax_equity.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=5, maxticks=10))
        ax_equity.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
        plt.setp(ax_equity.get_xticklabels(), rotation=15, ha="right")

        # Titles
        ax_equity.set_title(f"SaaS MATRIX: {rule_name} | {symbol} {timeframe} | Trades:{trades_count} | Sharpe:{sharpe:.2f}", color=TEXT_PRIMARY, fontsize=14, fontweight="bold", pad=28)
        subtitle_text = f"Profit: ${profit:,.2f}  |  WR: {win_rate:.1f}%  |  Max DD: {max_dd:.2f}%  |  Trades: {trades_count}  |  Sharpe: {sharpe:.2f}  |  PF: {pf:.2f}"
        ax_equity.text(0.5, 1.05, subtitle_text, color=TEXT_MUTED, fontsize=10.5, ha="center", va="bottom", transform=ax_equity.transAxes)

        # -- B. Strategy Parameters rounded panel (Bottom Left) --
        ax_params.axis("off")
        ax_params.set_facecolor(BG_COLOR)

        box = FancyBboxPatch(
            (0.01, 0.05), 0.98, 0.9,
            boxstyle="round,pad=0.01",
            ec=ORANGE_WARN, fc=PANEL_COLOR, lw=1.2,
            transform=ax_params.transAxes
        )
        ax_params.add_patch(box)

        cond_strs = []
        for cond in conditions:
            cond_strs.append(f"{cond['feature']} {cond['op']} {cond['value']}")
        cond_full_str = " AND\n                 ".join(cond_strs) if cond_strs else "None"

        param_text = (
            " STRATEGY PARAMETERS\n"
            " -------------------\n"
            f" symbol     : {symbol}\n"
            f" style      : {style}  |  risk_level: {risk_level}\n"
            f" timeframe  : {timeframe}  |  direction: {direction}\n"
            f" rule_name  : {rule_name}\n"
            f" conditions : {cond_full_str}\n"
            f" exits      : tp: {tp_mult}x ATR  |  sl: {sl_mult}x ATR\n"
            f" horizon    : {horizon} bars  |  atr_exits: {atr_eff}% hit-rate"
        )

        ax_params.text(
            0.05, 0.85, param_text,
            color=ORANGE_WARN, fontsize=9.5, family="monospace",
            va="top", transform=ax_params.transAxes,
            linespacing=1.6
        )

        # -- C. Monthly Return Heatmap (Bottom Right) --
        self.style_subplot(ax_hist, "Monthly Returns (%)")
        
        df_eq = pd.DataFrame({"equity": equity_curve}, index=pd.to_datetime(equity_dates))
        monthly_last = df_eq["equity"].resample("ME").last().ffill().fillna(1000.0)
        
        monthly_returns = []
        prev_equity = equity_curve[0] if len(equity_curve) > 0 else 1000.0
        
        for date, eq in monthly_last.items():
            ret = (eq - prev_equity) / (prev_equity + 1e-9) * 100
            monthly_returns.append({
                "year": date.year,
                "month": date.month,
                "return_pct": ret
            })
            prev_equity = eq
            
        df_m = pd.DataFrame(monthly_returns)
        if not df_m.empty:
            pivot = df_m.pivot_table(values="return_pct", index="year", columns="month", aggfunc="sum")
            all_years = sorted(list(df_eq.index.year.unique()))
            if not all_years:
                all_years = [2023, 2024, 2025]
                
            pivot = pivot.reindex(index=all_years, columns=range(1, 13)).fillna(0.0)
            
            # Plot Heatmap
            cmap = plt.get_cmap("RdYlGn")
            im = ax_hist.imshow(pivot.values, cmap=cmap, aspect="auto", vmin=-10, vmax=10, origin="upper")
            
            ax_hist.set_xticks(range(12))
            ax_hist.set_xticklabels(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], fontsize=8.5, color=TEXT_MUTED)
            ax_hist.set_yticks(range(len(all_years)))
            ax_hist.set_yticklabels(all_years, fontsize=8.5, color=TEXT_MUTED)
            ax_hist.grid(False)
            
            # Annotations
            for i in range(len(all_years)):
                for j in range(12):
                    val = pivot.values[i, j]
                    text_val = f"{val:+.1f}%" if abs(val) > 1e-4 else "0.0%"
                    color_text = "white" if abs(val) > 2.0 else TEXT_MUTED
                    ax_hist.text(j, i, text_val, ha="center", va="center", color=color_text, fontsize=9, fontweight="bold")
                    
            for spine in ax_hist.spines.values():
                spine.set_color(BORDER_COLOR)
                spine.set_linewidth(1.0)
        else:
            ax_hist.text(0.5, 0.5, "No Trades Mapped", ha="center", color=TEXT_MUTED, transform=ax_hist.transAxes)

        # Save premium layout
        plt.savefig(out_png, dpi=160, facecolor=BG_COLOR, bbox_inches="tight")
        plt.close()
        logger.info(f"Dashboard rendered successfully -> {out_png}")

    def render_all_dashboards(self):
        logger.info("Starting Live Dashboard generation process...")
        detail_files = glob.glob(os.path.join(RESULTS_DIR, "top_strategy_detail_*.json"))
        master_file = os.path.join(RESULTS_DIR, "top_strategy_detail.json")
        
        if os.path.exists(master_file) and master_file not in detail_files:
            detail_files.append(master_file)
            
        if not detail_files:
            logger.warning("No detailed strategy JSON files found to visualize.")
            return
            
        for fp in sorted(detail_files):
            fname = os.path.basename(fp)
            if "detail_" in fname:
                # Replace prefix and suffix to yield cleaner names
                sym_clean = fname.replace("top_strategy_detail_", "").replace(".json", "")
                out_name = f"{sym_clean}_best_strategy.png"
            else:
                out_name = "pnl_curve.png"
                
            out_path = os.path.join(CHARTS_DIR, out_name)
            try:
                self.render_dashboard(fp, out_path)
            except Exception as e:
                logger.error(f"Failed rendering dashboard for {fname}: {e}")

def run():
    visualizer = LiveDashboardAgent()
    visualizer.render_all_dashboards()

if __name__ == "__main__":
    run()
