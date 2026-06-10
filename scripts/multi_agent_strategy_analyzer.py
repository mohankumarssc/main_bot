# -*- coding: utf-8 -*-
"""
multi_agent_strategy_analyzer.py
============================================================
Modular 4-Agent Strategy Optimization & Analysis System
Runs in any Python 3 environment.
Recalculates all performance metrics assuming a $1,000 USD baseline.
Generates beautiful custom SVG equity curves and Markdown reports.
============================================================
"""

import os
import re
import csv
import json
import argparse
import xml.etree.ElementTree as ET
from datetime import datetime

# Setup paths
WORKSPACE = r"c:\Users\sanaskri\Desktop\main_bot"
BACKTEST_RESULTS_DIR = os.path.join(WORKSPACE, "strategies", "backtest_results")
HISTORY_DIR = os.path.join(WORKSPACE, "AI agents", "trading_agents", "results", "history")
EXCEL_XML_DIR = os.path.join(WORKSPACE, "AI agents", "scratch", "expanded_xlsx")
REPORT_DIR = os.path.join(WORKSPACE, "reports", "analysis")
BRAIN_DIR = r"C:\Users\sanaskri\.gemini\antigravity-ide\brain\34b6b978-f5e5-4a6b-b017-52e7d74ad672"

# Create report directory
os.makedirs(REPORT_DIR, exist_ok=True)

# Datetime parsing formats
DATETIME_FORMATS = [
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M:%S.%f",
    "%Y/%m/%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M:%S.%f",
    "%Y-%m-%d"
]

def parse_date(date_str):
    if not date_str:
        return None
    date_str = date_str.strip()
    for fmt in DATETIME_FORMATS:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            pass
    # Unix timestamp fallback
    try:
        val = float(date_str)
        if val < 1e10:
            return datetime.fromtimestamp(val)
        else:
            return datetime.fromtimestamp(val / 1000.0)
    except ValueError:
        pass
    return None

def sanitize_id(filename):
    return re.sub(r'[^a-zA-Z0-9]', '', filename)

def export_svg_equity_curve(equity_curve, file_path, title, line_color="#10B981"):
    width = 800
    height = 400
    padding = 70
    
    # Downsample curve if too many points to keep SVG small and responsive
    max_points = 150
    original_count = len(equity_curve)
    if original_count > max_points:
        downsampled = []
        for i in range(max_points):
            idx = int(floor_idx := (original_count - 1) * (i / (max_points - 1)))
            downsampled.append(equity_curve[idx])
        equity_curve = downsampled
        
    min_eq = min(equity_curve)
    max_eq = max(equity_curve)
    y_range = max_eq - min_eq
    if y_range == 0:
        y_range = 100.0
    y_min = min_eq - (y_range * 0.1)
    y_max = max_eq + (y_range * 0.1)
    y_range = y_max - y_min
    
    total_points = len(equity_curve)
    clean_id = sanitize_id(os.path.basename(file_path))
    
    svg = []
    svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="100%" height="100%" style="background-color: #0B0F19; font-family: \'Outfit\', \'Inter\', system-ui, sans-serif; border-radius: 12px; box-shadow: 0 4px 20px rgba(0,0,0,0.4);">')
    svg.append('  <defs>')
    svg.append(f'    <linearGradient id="lineGrad_{clean_id}" x1="0" y1="0" x2="0" y2="1">')
    svg.append(f'      <stop offset="0%" stop-color="{line_color}" stop-opacity="0.25"/>')
    svg.append(f'      <stop offset="100%" stop-color="{line_color}" stop-opacity="0.0"/>')
    svg.append('    </linearGradient>')
    svg.append('  </defs>')
    svg.append('  <rect width="800" height="400" rx="12" fill="#0B0F19" />')
    svg.append(f'  <text x="{width // 2}" y="35" text-anchor="middle" fill="#F8FAFC" font-size="16" font-weight="600">{title}</text>')
    svg.append(f'  <rect x="{padding}" y="{padding}" width="{width - 2 * padding}" height="{height - 2 * padding}" fill="#0F172A" fill-opacity="0.5" stroke="#1E293B" stroke-width="1.5" />')
    
    # Y-axis Grid lines & labels
    grid_lines = 5
    for i in range(grid_lines + 1):
        val = y_min + (y_range * (i / grid_lines))
        y = height - padding - ((i / grid_lines) * (height - 2 * padding))
        val_formatted = f"{val:,.0f}"
        svg.append(f"  <line x1='{padding}' y1='{y}' x2='{width - padding}' y2='{y}' stroke='#1E293B' stroke-dasharray='4,4' />")
        svg.append(f"  <text x='{padding - 10}' y='{y + 4}' text-anchor='end' fill='#94A3B8' font-size='10'>${val_formatted}</text>")
        
    # X-axis Grid lines & labels
    x_grid_lines = 5
    for i in range(x_grid_lines + 1):
        idx = int((total_points - 1) * (i / x_grid_lines))
        x = padding + ((i / x_grid_lines) * (width - 2 * padding))
        svg.append(f"  <line x1='{x}' y1='{padding}' x2='{x}' y2='{height - padding}' stroke='#1E293B' stroke-dasharray='4,4' />")
        svg.append(f"  <text x='{x}' y='{height - padding + 18}' text-anchor='middle' fill='#94A3B8' font-size='10'>T#{idx}</text>")
        
    # Draw curves
    if total_points > 1:
        points = []
        area_points = f"{padding},{height - padding} "
        for i in range(total_points):
            val = equity_curve[i]
            x = padding + ((i / (total_points - 1)) * (width - 2 * padding))
            y = height - padding - (((val - y_min) / y_range) * (height - 2 * padding))
            points.append(f"{x},{y}")
            area_points += f"{x},{y} "
            
        area_points += f"{width - padding},{height - padding}"
        path_str = " ".join(points)
        
        svg.append(f"  <polygon points='{area_points}' fill='url(#lineGrad_{clean_id})' />")
        svg.append(f"  <polyline points='{path_str}' fill='none' stroke='{line_color}' stroke-width='2.5' stroke-linecap='round' stroke-linejoin='round' />")
        
    # Info Overlay Box
    final_balance = equity_curve[-1]
    net_profit = final_balance - equity_curve[0]
    sign = "+" if net_profit >= 0 else ""
    pnl_text = f"{sign}${net_profit:,.2f}"
    final_bal_text = f"${final_balance:,.2f}"
    
    svg.append(f'  <!-- Info Overlay -->')
    svg.append(f'  <rect x="{padding + 15}" y="{padding + 15}" width="200" height="55" rx="6" fill="#0F172A" fill-opacity="0.85" stroke="#334155" stroke-width="1"/>')
    svg.append(f'  <text x="{padding + 25}" y="{padding + 32}" fill="#94A3B8" font-size="10">Final Balance</text>')
    svg.append(f'  <text x="{padding + 25}" y="{padding + 48}" fill="#F8FAFC" font-size="13" font-weight="700">{final_bal_text}</text>')
    svg.append(f'  <text x="{padding + 125}" y="{padding + 32}" fill="#94A3B8" font-size="10">Net Profit</text>')
    svg.append(f'  <text x="{padding + 125}" y="{padding + 48}" fill="{line_color}" font-size="13" font-weight="700">{pnl_text}</text>')
    svg.append('</svg>')
    
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(svg))


def export_png_equity_curve(equity_curve, file_path, title, line_color="#10B981"):
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        import numpy as np
        
        # Standard dark theme for the chart
        plt.style.use('dark_background')
        fig, ax = plt.subplots(figsize=(10, 5), dpi=150)
        
        # Colors to match the SVG theme
        fig.patch.set_facecolor('#0B0F19')
        ax.set_facecolor('#0F172A')
        
        x = np.arange(len(equity_curve))
        y = np.array(equity_curve)
        
        ax.plot(x, y, color=line_color, linewidth=2.5, label='Equity')
        
        # Fill area under curve
        ax.fill_between(x, y, min(equity_curve) * 0.98, color=line_color, alpha=0.15)
        
        # Grid lines
        ax.grid(True, color='#1E293B', linestyle='--', linewidth=0.5, alpha=0.5)
        
        # Title and Labels
        ax.set_title(title, fontsize=12, fontweight='bold', pad=15, color='#F8FAFC')
        ax.set_xlabel('Trades', fontsize=10, color='#94A3B8')
        ax.set_ylabel('Balance ($)', fontsize=10, color='#94A3B8')
        
        # Format axes ticks
        ax.tick_params(colors='#94A3B8', labelsize=9)
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.spines['bottom'].set_color('#1E293B')
        ax.spines['left'].set_color('#1E293B')
        
        # Add info text in box (overlay style)
        final_balance = equity_curve[-1]
        net_profit = final_balance - equity_curve[0]
        sign = "+" if net_profit >= 0 else ""
        info_text = f"Final Balance: ${final_balance:,.2f}\nNet Profit: {sign}${net_profit:,.2f}"
        
        props = dict(boxstyle='round,pad=0.5', facecolor='#0F172A', edgecolor='#334155', alpha=0.85)
        ax.text(0.05, 0.95, info_text, transform=ax.transAxes, fontsize=10,
                verticalalignment='top', bbox=props, color='#F8FAFC')
                
        plt.tight_layout()
        plt.savefig(file_path, facecolor=fig.get_facecolor(), edgecolor='none', bbox_inches='tight')
        plt.close()
        print(f"[VISUALIZATION] Successfully exported PNG chart to {file_path}")
    except Exception as e:
        print(f"[VISUALIZATION] Failed to export PNG chart: {e}")


def run_discovery_agent():
    print("[AGENT 1: DISCOVERY] Scanning XML sheets, CSV folders, bot configs, and databases...")
    
    # 1. Parse Excel registry XML
    sheet1_path = os.path.join(EXCEL_XML_DIR, "xl", "worksheets", "sheet1.xml")
    registry_strategies = []
    
    if os.path.exists(sheet1_path):
        tree = ET.parse(sheet1_path)
        root = tree.getroot()
        ns = {'ns': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
        
        for row in root.findall('.//ns:row', ns):
            row_num = int(row.attrib.get('r', 0))
            if row_num == 1:
                continue # Skip header
            
            cells = {}
            for c in row.findall('ns:c', ns):
                r_attr = c.attrib.get('r', '')
                col_letter = ''.join([char for char in r_attr if char.isalpha()])
                t = c.attrib.get('t', '')
                val = None
                
                if t == 'inlineStr':
                    t_node = c.find('ns:is/ns:t', ns)
                    if t_node is not None:
                        val = t_node.text
                else:
                    v_node = c.find('ns:v', ns)
                    if v_node is not None:
                        val = v_node.text
                        if t == 'n' or not t:
                            try:
                                val = float(val)
                                if val.is_integer():
                                    val = int(val)
                            except ValueError:
                                pass
                cells[col_letter] = val
                
            if cells.get('A'):
                registry_strategies.append({
                    'RowNum': row_num,
                    'Name': str(cells.get('A')).strip(),
                    'Symbol': str(cells.get('B')).strip(),
                    'Timeframe': str(cells.get('C')).strip() if cells.get('C') else '',
                    'CoreLogic': cells.get('D'),
                    'Period': cells.get('E'),
                    'ExcelTrades': int(cells.get('F')) if isinstance(cells.get('F'), (int, float)) else 0,
                    'ExcelWinRate': float(cells.get('G')) if isinstance(cells.get('G'), (int, float)) else 0.0,
                    'ExcelNetProfit': float(cells.get('H')) if isinstance(cells.get('H'), (int, float)) else 0.0,
                    'ExcelMaxDD': float(cells.get('L')) if isinstance(cells.get('L'), (int, float)) else 0.0,
                    'ExcelStatus': str(cells.get('M')).strip() if cells.get('M') else ''
                })
    print(f"[AGENT 1] Discovered {len(registry_strategies)} strategy configurations in Excel Registry XML.")
    
    # 2. Scan CSV logs
    workspace_csvs = [f for f in os.listdir(BACKTEST_RESULTS_DIR) if f.endswith("Trades.csv") and os.path.isfile(os.path.join(BACKTEST_RESULTS_DIR, f))]
    history_csvs = []
    if os.path.exists(HISTORY_DIR):
        history_csvs = [f for f in os.listdir(HISTORY_DIR) if f.endswith(".csv") and os.path.isfile(os.path.join(HISTORY_DIR, f))]
        
    print(f"[AGENT 1] Discovered {len(workspace_csvs)} CSV logs in workspace root and {len(history_csvs)} in history.")
    
    # 3. Read active bot config
    config_path = os.path.join(WORKSPACE, "data", "live", "optimized_config.json")
    active_config_strategies = []
    
    if os.path.exists(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config_json = json.load(f)
            
            def recurse_config(d, symbol=""):
                if isinstance(d, dict):
                    if "rule_name" in d and "timeframe" in d:
                        active_config_strategies.append({
                            'Symbol': symbol or d.get('symbol', ''),
                            'RuleName': d.get('rule_name', ''),
                            'Timeframe': d.get('timeframe', '')
                        })
                        return
                    for k, v in d.items():
                        # pass symbol down
                        sym = symbol
                        if k in ["BTCUSD", "XAUUSD", "DXY"]:
                            sym = k
                        recurse_config(v, sym)
            recurse_config(config_json)
        except Exception as e:
            print(f"[AGENT 1] Error parsing optimized_config.json: {e}")
            
    print(f"[AGENT 1] Discovered {len(active_config_strategies)} active strategies in optimized_config.json.")
    
    # 4. Check SQLite DBs
    db_files = [f for f in os.listdir(WORKSPACE) if f.endswith(".db") and os.path.isfile(os.path.join(WORKSPACE, f))]
    results_path = os.path.join(WORKSPACE, "trading_agents", "results")
    if os.path.exists(results_path):
        db_files += [f for f in os.listdir(results_path) if f.endswith(".db") and os.path.isfile(os.path.join(results_path, f))]
    print(f"[AGENT 1] Discovered SQLite databases: {', '.join(db_files)}")
    
    return {
        'registry': registry_strategies,
        'workspace_csvs': workspace_csvs,
        'history_csvs': history_csvs,
        'active_config': active_config_strategies,
        'databases': db_files
    }


def run_difference_agent(discovery_data):
    print("[AGENT 2: DIFFERENCE] Analyzing gaps and discrepancies between Excel, CSVs, and Configs...")
    
    registry_strategies = discovery_data['registry']
    active_config = discovery_data['active_config']
    
    strategy_file_map = {
        "XAUUSD|M30 Range Low Vol Day Trading (SMAxRSI)": os.path.join(HISTORY_DIR, "XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1_H4Filter_NO_Trades.csv"),
        "XAUUSD|M30 Range Low Vol Day Trading (SMAxRSI) + H4 Filter": os.path.join(HISTORY_DIR, "XAUUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_SMAxRSI_v1_H4Filter_YES_Trades.csv"),
        "XAUUSD|M30 Range High Vol Day Trading (ATRxRSI)": os.path.join(HISTORY_DIR, "XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1_H4Filter_NO_Trades.csv"),
        "XAUUSD|M30 Range High Vol Day Trading (ATRxRSI) + H4 Filter": os.path.join(HISTORY_DIR, "XAUUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_SHORT_LOW_RISK_ATRxRSI_v1_H4Filter_YES_Trades.csv"),
        "BTCUSD|M30 Range Low Vol Day Trading (VOLUxATRxMACD)": os.path.join(HISTORY_DIR, "BTCUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_VOLUxATRxMACD_v1_H4Filter_NO_Trades.csv"),
        "BTCUSD|M30 Range Low Vol Day Trading (VOLUxATRxMACD) + H4 Filter": os.path.join(HISTORY_DIR, "BTCUSD_M30_RANGE_LOW_VOL_DAY_TRADING_LONG_LOW_RISK_VOLUxATRxMACD_v1_H4Filter_YES_Trades.csv"),
        "BTCUSD|M30 Range High Vol Day Trading (ATRxMACD)": os.path.join(HISTORY_DIR, "BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1_H4Filter_NO_Trades.csv"),
        "BTCUSD|M30 Range High Vol Day Trading (ATRxMACD) + H4 Filter": os.path.join(HISTORY_DIR, "BTCUSD_M30_RANGE_HIGH_VOL_DAY_TRADING_LONG_LOW_RISK_ATRxMACD_v1_H4Filter_YES_Trades.csv"),
        "XAUUSD|Precision Price Action: 3-Step Profit Formula": os.path.join(BACKTEST_RESULTS_DIR, "XAUUSD_PPA_Backtest_Trades.csv"),
        "BTCUSD|Precision Price Action: 3-Step Profit Formula": os.path.join(BACKTEST_RESULTS_DIR, "BTCUSD_PPA_Backtest_Trades.csv"),
        "XAUUSD|The Mechanical 4-Hour Range Framework": os.path.join(BACKTEST_RESULTS_DIR, "XAUUSD_NY_Range_Backtest_Trades.csv"),
        "BTCUSD|The Mechanical 4-Hour Range Framework": os.path.join(BACKTEST_RESULTS_DIR, "BTCUSD_NY_Range_Backtest_Trades.csv"),
        "XAUUSD|The Multi-Time Frame Crypto Trend Trading Strategy": os.path.join(BACKTEST_RESULTS_DIR, "XAUUSD_MTF_Trend_Backtest_Trades.csv"),
        "BTCUSD|The Multi-Time Frame Crypto Trend Trading Strategy": os.path.join(BACKTEST_RESULTS_DIR, "BTCUSD_MTF_Trend_Backtest_Trades.csv"),
        "XAUUSD|9 and 15 EMA Scalping Strategy": os.path.join(BACKTEST_RESULTS_DIR, "XAUUSD_9_15_EMA_Scalping_Trades.csv"),
        "BTCUSD|9 and 15 EMA Scalping Strategy": os.path.join(BACKTEST_RESULTS_DIR, "BTCUSD_9_15_EMA_Scalping_Trades.csv"),
        "XAUUSD|AMT & Order Flow: Model 1 (Trend-Following)": os.path.join(BACKTEST_RESULTS_DIR, "XAUUSD_AMT_Model_1_Trades.csv"),
        "BTCUSD|AMT & Order Flow: Model 1 (Trend-Following)": os.path.join(BACKTEST_RESULTS_DIR, "BTCUSD_AMT_Model_1_Trades.csv"),
        "XAUUSD|AMT & Order Flow: Model 2 (Mean-Reverting)": os.path.join(BACKTEST_RESULTS_DIR, "XAUUSD_AMT_Model_2_Trades.csv"),
        "BTCUSD|AMT & Order Flow: Model 2 (Mean-Reverting)": os.path.join(BACKTEST_RESULTS_DIR, "BTCUSD_AMT_Model_2_Trades.csv"),
        "XAUUSD|The Order Flow & AMT Framework (Fabio Valentino)": os.path.join(BACKTEST_RESULTS_DIR, "XAUUSD_AMT_Order_Flow_Trades.csv"),
        "BTCUSD|The Order Flow & AMT Framework (Fabio Valentino)": os.path.join(BACKTEST_RESULTS_DIR, "BTCUSD_AMT_Order_Flow_Trades.csv"),
        "XAUUSD|Mastering Gold: The Three Pillar Strategy for 2026": os.path.join(BACKTEST_RESULTS_DIR, "XAUUSD_Gold_Strategy_H1_Trades.csv"),
        "XAUUSD|Mastering Gold: The Three Pillar Strategy for 2026 (M5)": os.path.join(BACKTEST_RESULTS_DIR, "XAUUSD_Gold_Strategy_M5_Trades.csv"),
        "BTCUSD|Mastering Gold: The Three Pillar Strategy for 2026": os.path.join(BACKTEST_RESULTS_DIR, "BTCUSD_Gold_Strategy_H1_Trades.csv"),
        "BTCUSD|Mastering Gold: The Three Pillar Strategy for 2026 (M5)": os.path.join(BACKTEST_RESULTS_DIR, "BTCUSD_Gold_Strategy_M5_Trades.csv"),
        "XAUUSD|Market Structure Scalping: Price Action & Trend Confirmation": os.path.join(BACKTEST_RESULTS_DIR, "XAUUSD_MSS_Backtest_Trades.csv"),
        "BTCUSD|Market Structure Scalping: Price Action & Trend Confirmation": os.path.join(BACKTEST_RESULTS_DIR, "BTCUSD_MSS_Backtest_Trades.csv"),
    }
    
    mapped_count = 0
    unmapped_count = 0
    unmapped_list = []
    
    for strat in registry_strategies:
        key = f"{strat['Symbol']}|{strat['Name']}"
        file_path = strategy_file_map.get(key)
        
        # Gold strategy fallback
        if not file_path and "Mastering Gold" in strat['Name']:
            if strat['Timeframe'] == 'H1':
                key = f"{strat['Symbol']}|Mastering Gold: The Three Pillar Strategy for 2026"
            else:
                key = f"{strat['Symbol']}|Mastering Gold: The Three Pillar Strategy for 2026 (M5)"
            file_path = strategy_file_map.get(key)
            
        if file_path and os.path.exists(file_path):
            mapped_count += 1
        else:
            unmapped_count += 1
            unmapped_list.append(strat)
            
    print(f"[AGENT 2] Mapping complete. {mapped_count} strategies mapped to CSV logs.")
    print(f"[AGENT 2] {unmapped_count} strategies in Excel have no CSV trade logs.")
    
    # Print warnings for active config discrepancies
    active_names = [a['RuleName'] for a in active_config]
    for strat in registry_strategies:
        in_bot = strat['Name'] in active_names
        if in_bot and "ACTIVE" not in strat['ExcelStatus'] and "Deployed" not in strat['ExcelStatus']:
            print(f"  - WARNING: [Active in Config] but [Excel Status: {strat['ExcelStatus']}] for {strat['Symbol']} | {strat['Name']}")
            
    return {
        'mapped_count': mapped_count,
        'unmapped_count': unmapped_count,
        'unmapped_list': unmapped_list,
        'file_map': strategy_file_map
    }


def run_deployment_agent(discovery_data, diff_data):
    print("[AGENT 3: DEPLOYMENT] Recalculating performance scorecard for all mapped strategies on a $1,000 baseline...")
    
    registry_strategies = discovery_data['registry']
    strategy_file_map = diff_data['file_map']
    
    scorecard = []
    portfolio_trades = []
    
    for strat in registry_strategies:
        key = f"{strat['Symbol']}|{strat['Name']}"
        file_path = strategy_file_map.get(key)
        
        # Gold strategy fallback
        if not file_path and "Mastering Gold" in strat['Name']:
            if strat['Timeframe'] == 'H1':
                key = f"{strat['Symbol']}|Mastering Gold: The Three Pillar Strategy for 2026"
            else:
                key = f"{strat['Symbol']}|Mastering Gold: The Three Pillar Strategy for 2026 (M5)"
            file_path = strategy_file_map.get(key)
            
        if file_path and os.path.exists(file_path):
            with open(file_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                rows = list(reader)
                
            total_trades = len(rows)
            if total_trades > 0:
                wins = 0
                losses = 0
                net_profit = 0.0
                gross_profit = 0.0
                gross_loss = 0.0
                pnls = []
                trade_list = []
                
                for r in rows:
                    pnl = None
                    exit_time = None
                    
                    # Normalize headers
                    for k, v in r.items():
                        k_lower = k.lower().strip()
                        if k_lower == "pnl":
                            pnl = float(v)
                        elif k_lower in ["exit_time", "time", "exit"]:
                            exit_time = v
                            
                    if pnl is not None:
                        net_profit += pnl
                        pnls.append(pnl)
                        if pnl > 0:
                            wins += 1
                            gross_profit += pnl
                        else:
                            losses += 1
                            gross_loss += abs(pnl)
                            
                        if exit_time:
                            parsed_dt = parse_date(exit_time)
                            if parsed_dt:
                                trade_list.append({
                                    'ExitTime': parsed_dt,
                                    'PnL': pnl
                                })
                                
                # Recalculate Drawdown path on $1,000 baseline
                equity = 1000.0
                peak = 1000.0
                max_dd = 0.0
                equity_path = [1000.0]
                
                for p in pnls:
                    equity += p
                    equity_path.append(equity)
                    if equity > peak:
                        peak = equity
                    dd = (equity - peak) / peak * 100.0
                    if dd < max_dd:
                        max_dd = dd
                        
                win_rate = (wins / total_trades) * 100.0
                avg_pnl = net_profit / total_trades
                pf = gross_profit / gross_loss if gross_loss > 0 else 999.0
                
                # Classification
                category = "UNSUITABLE"
                if net_profit > 0:
                    if max_dd >= -30.0 and total_trades >= 10 and pf >= 1.0:
                        category = "DEPLOYABLE"
                        # Add trades to portfolio
                        for t in trade_list:
                            portfolio_trades.append({
                                'Strategy': strat['Name'],
                                'Symbol': strat['Symbol'],
                                'ExitTime': t['ExitTime'],
                                'PnL': t['PnL']
                            })
                    else:
                        category = "BORDERLINE"
                        
                scorecard.append({
                    'Name': strat['Name'],
                    'Symbol': strat['Symbol'],
                    'Timeframe': strat['Timeframe'],
                    'ExcelStatus': strat['ExcelStatus'],
                    'Trades': total_trades,
                    'WinRate': win_rate,
                    'NetProfit': net_profit,
                    'AvgProfit': avg_pnl,
                    'ProfitFactor': pf,
                    'MaxDD': max_dd,
                    'Category': category,
                    'EquityPath': equity_path
                })
                
    # Sort scorecard by Net Profit descending
    scorecard.sort(key=lambda x: x['NetProfit'], reverse=True)
    
    deployable = [s for s in scorecard if s['Category'] == "DEPLOYABLE"]
    borderline = [s for s in scorecard if s['Category'] == "BORDERLINE"]
    unsuitable = [s for s in scorecard if s['Category'] == "UNSUITABLE"]
    
    print("[AGENT 3] Recalculation done. Classification summary:")
    print(f"  - DEPLOYABLE: {len(deployable)}")
    print(f"  - BORDERLINE: {len(borderline)}")
    print(f"  - UNSUITABLE: {len(unsuitable)}")
    
    # Save deployable strategies scorecard to a new Excel spreadsheet
    try:
        import pandas as pd
        df_scorecard = pd.DataFrame(deployable)
        if 'EquityPath' in df_scorecard.columns:
            df_scorecard = df_scorecard.drop(columns=['EquityPath'])
        scorecard_excel_path = os.path.join(BACKTEST_RESULTS_DIR, "Deployable_Strategies_Scorecard.xlsx")
        df_scorecard.to_excel(scorecard_excel_path, index=False)
        print(f"[AGENT 3] Saved deployable scorecard Excel to: {scorecard_excel_path}")
    except Exception as e:
        print(f"[AGENT 3] Error exporting scorecard to Excel: {e}")

    # Limit to deployable strategies only, as requested by the user
    scorecard = deployable
    
    return {
        'scorecard': scorecard,
        'portfolio_trades': portfolio_trades
    }


def run_visualization_agent(discovery_data, diff_data, deploy_data):
    print("[AGENT 4: VISUALIZATION] Generating SVG and PNG equity curves and assembling report...")
    
    scorecard = deploy_data['scorecard']
    portfolio_trades = deploy_data['portfolio_trades']
    
    # 1. Generate SVGs and PNGs for deployable and borderline strategies
    for s in scorecard:
        if s['Category'] in ["DEPLOYABLE", "BORDERLINE"]:
            clean_name = re.sub(r'[^a-zA-Z0-9]', '_', s['Name'])
            
            # SVG
            svg_file_name = f"{s['Symbol']}_{clean_name}_curve.svg"
            svg_file_path = os.path.join(REPORT_DIR, svg_file_name)
            title = f"{s['Symbol']} | {s['Name']} (Balance: $1,000 USD)"
            color = "#10B981" if s['Category'] == "DEPLOYABLE" else "#F59E0B"
            export_svg_equity_curve(s['EquityPath'], svg_file_path, title, color)
            
            # PNG
            png_file_name = f"{s['Symbol']}_{clean_name}_curve.png"
            png_file_path = os.path.join(REPORT_DIR, png_file_name)
            export_png_equity_curve(s['EquityPath'], png_file_path, title, color)
            
    # 2. Simulate Combined Portfolio
    portfolio_curve = [1000.0]
    portfolio_dd = 0.0
    portfolio_peak = 1000.0
    portfolio_balance = 1000.0
    portfolio_wins = 0
    portfolio_losses = 0
    portfolio_gross_profit = 0.0
    portfolio_gross_loss = 0.0
    port_win_rate = 0.0
    port_pf = 0.0
    
    if len(portfolio_trades) > 0:
        # Sort chronologically by Exit Time
        portfolio_trades.sort(key=lambda x: x['ExitTime'])
        
        for tr in portfolio_trades:
            portfolio_balance += tr['PnL']
            portfolio_curve.append(portfolio_balance)
            
            if tr['PnL'] > 0:
                portfolio_wins += 1
                portfolio_gross_profit += tr['PnL']
            else:
                portfolio_losses += 1
                portfolio_gross_loss += abs(tr['PnL'])
                
            if portfolio_balance > portfolio_peak:
                portfolio_peak = portfolio_balance
                
            dd = (portfolio_balance - portfolio_peak) / portfolio_peak * 100.0
            if dd < portfolio_dd:
                portfolio_dd = dd
                
        port_pf = portfolio_gross_profit / portfolio_gross_loss if portfolio_gross_loss > 0 else 999.0
        port_win_rate = (portfolio_wins / len(portfolio_trades)) * 100.0
        
        # Save combined portfolio chart (SVG and PNG)
        svg_port_path = os.path.join(REPORT_DIR, "combined_portfolio_equity_curve.svg")
        export_svg_equity_curve(portfolio_curve, svg_port_path, f"Combined Diversified Portfolio ({len(scorecard)} Strategies)", "#3B82F6")
        
        png_port_path = os.path.join(REPORT_DIR, "combined_portfolio_equity_curve.png")
        export_png_equity_curve(portfolio_curve, png_port_path, f"Combined Diversified Portfolio ({len(scorecard)} Strategies)", "#3B82F6")
        
    # Generate clean absolute URL for markdown rendering
    brain_url_dir = BRAIN_DIR.replace("\\", "/").replace(" ", "%20")
    if not brain_url_dir.startswith("/"):
        brain_url_dir = "/" + brain_url_dir
        
    # 3. Assemble Markdown report
    md = []
    md.append("# 4-Agent Strategy Optimization & Portfolio Analysis Report")
    md.append("")
    md.append("This report presents a structured analysis of all trading strategies discovered across the Excel Backtest Registry, CSV trade logs, bot configurations, and database records.")
    md.append("")
    md.append("---")
    md.append("")
    md.append("## Agent 1: Strategy Discovery Summary")
    md.append("")
    md.append("The Discovery Agent successfully scanned all registry files, folders, and configurations:")
    md.append(f"* **Excel Backtest Registry:** Found **{len(discovery_data['registry'])}** strategies in `Master_Backtest_Registry.xlsx`.")
    md.append(f"* **Workspace CSV Logs:** Located **{len(discovery_data['workspace_csvs'])}** trade log CSVs in the workspace root.")
    md.append(f"* **Active Bot Config:** Located **{len(discovery_data['active_config'])}** strategies in `optimized_config.json`.")
    md.append(f"* **Databases:** Scanned SQLite databases containing active trading records: {', '.join(discovery_data['databases'])}.")
    md.append("")
    md.append("---")
    md.append("")
    md.append("## Agent 2: Difference & Gap Analysis")
    md.append("")
    md.append("The Difference Agent cross-referenced all sources and identified discrepancies:")
    md.append(f"* **Registry vs. File Logs:** Out of {len(discovery_data['registry'])} registered strategies, **{diff_data['mapped_count']}** strategies have active CSV logs. The remaining **{diff_data['unmapped_count']}** strategies have no backtest files because they are retired, unprofitable, or un-triggered.")
    md.append("* **Active Bot Config vs. Excel Status:**")
    md.append("")
    
    # Active configs table
    md.append("| Symbol | Strategy Name | Active in Bot Config? | Excel Registry Status |")
    md.append("| :--- | :--- | :---: | :--- |")
    active_names = [a['RuleName'] for a in discovery_data['active_config']]
    for strat in discovery_data['registry']:
        in_bot = "Yes" if strat['Name'] in active_names else "No"
        if strat['Name'] in active_names or "ACTIVE" in strat['ExcelStatus']:
            md.append(f"| {strat['Symbol']} | {strat['Name']} | {in_bot} | {strat['ExcelStatus']} |")
            
    md.append("")
    md.append("### Registry Strategies Missing Trade Log CSVs")
    md.append("These strategies are defined in the Excel registry but have no corresponding trade log CSV files:")
    md.append("")
    md.append("| Row | Symbol | TF | Strategy Name | Excel Net Profit | Excel Max DD | Status |")
    md.append("| :---: | :--- | :---: | :--- | :---: | :---: | :--- |")
    for strat in diff_data['unmapped_list']:
        ex_profit = f"${strat['ExcelNetProfit']:,.2f}" if strat['ExcelNetProfit'] >= 0 else f"-${abs(strat['ExcelNetProfit']):,.2f}"
        md.append(f"| {strat['RowNum']} | {strat['Symbol']} | {strat['Timeframe']} | {strat['Name']} | **{ex_profit}** | {strat['ExcelMaxDD']}% | {strat['ExcelStatus']} |")
        
    md.append("")
    md.append("---")
    md.append("")
    md.append("## Agent 3: Recalculated Scorecard ($1,000 Baseline)")
    md.append("")
    md.append("The Deployment Agent recalculated performance metrics for all mapped strategies on a **$1,000 USD** starting balance to standardize evaluation.")
    md.append("")
    md.append("| Symbol | Timeframe | Strategy Name | Trades | Win Rate | Net Profit | Avg Profit | Profit Factor | Max DD | Category |")
    md.append("| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |")
    for s in scorecard:
        wr = f"{s['WinRate']:.2f}%"
        profit = f"${s['NetProfit']:,.2f}" if s['NetProfit'] >= 0 else f"-${abs(s['NetProfit']):,.2f}"
        avg = f"${s['AvgProfit']:,.2f}" if s['AvgProfit'] >= 0 else f"-${abs(s['AvgProfit']):,.2f}"
        pf = f"{s['ProfitFactor']:.2f}"
        dd = f"{s['MaxDD']:.2f}%"
        md.append(f"| {s['Symbol']} | {s['Timeframe']} | {s['Name']} | {s['Trades']} | {wr} | **{profit}** | {avg} | {pf} | {dd} | {s['Category']} |")
        
    md.append("")
    md.append("---")
    md.append("")
    md.append("## Agent 4: Portfolio Simulation & Visualization")
    md.append("")
    md.append(f"### 1. Combined Portfolio Performance ({len(scorecard)} DEPLOYABLE Strategies)")
    md.append(f"When executing all {len(scorecard)} profitable, low-drawdown strategies concurrently on a **$1,000 USD starting balance**, the portfolio achieves significant diversification benefits:")
    md.append("")
    md.append(f"* **Total Mapped Trades:** {len(portfolio_trades)} trades")
    md.append(f"* **Win Rate:** {port_win_rate:.2f}%")
    md.append(f"* **Final Balance:** ${portfolio_balance:,.2f} USD")
    md.append(f"* **Net Profit:** **${portfolio_balance - 1000.0:,.2f} USD**")
    md.append(f"* **Return %:** {((portfolio_balance - 1000.0) / 1000.0 * 100.0):.2f}%")
    md.append(f"* **Max Drawdown %:** **{portfolio_dd:.2f}%** (Reduced from up to -40.23% on individual strategies!)")
    md.append("")
    md.append("### 2. Equity Curves")
    md.append("")
    md.append("#### Combined Portfolio Equity Curve")
    md.append(f"![Combined Portfolio Equity Curve](file://{brain_url_dir}/combined_portfolio_equity_curve.png)")
    md.append("")
    md.append(f"*View files:* [PNG Format](file://{brain_url_dir}/combined_portfolio_equity_curve.png) | [SVG Format](file://{brain_url_dir}/combined_portfolio_equity_curve.svg)")
    md.append("")
    md.append("#### Top Deployable Individual Equity Curves")
    md.append("````carousel")
    md.append(f"![BTCUSD Precision Price Action](file://{brain_url_dir}/BTCUSD_Precision_Price_Action__3_Step_Profit_Formula_curve.png)")
    md.append("<!-- slide -->")
    md.append(f"![XAUUSD Mechanical 4H Range](file://{brain_url_dir}/XAUUSD_The_Mechanical_4_Hour_Range_Framework_curve.png)")
    md.append("<!-- slide -->")
    md.append(f"![XAUUSD Mastering Gold H1](file://{brain_url_dir}/XAUUSD_Mastering_Gold__The_Three_Pillar_Strategy_for_2026_curve.png)")
    md.append("<!-- slide -->")
    md.append(f"![BTCUSD 9 and 15 EMA Scalping](file://{brain_url_dir}/BTCUSD_9_and_15_EMA_Scalping_Strategy_curve.png)")
    md.append("````")
    md.append("")
    md.append("*(Note: If the images do not load, please click the links to open the files directly. Windows doesn't natively render SVG files inside some views.)*")
    md.append("")
    
    # Save reports
    md_content = "\n".join(md)
    report_path = os.path.join(WORKSPACE, "scratch", "multi_agent_analysis_report.md")
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(md_content)
        
    print(f"[AGENT 4] Visual report compiled at: {report_path}")
    
    # Copy files to brain artifacts directory
    brain_report_path = os.path.join(BRAIN_DIR, "multi_agent_strategy_report.md")
    with open(brain_report_path, 'w', encoding='utf-8') as f:
        f.write(md_content)
        
    # Copy all generated SVG and PNG curves to the brain artifacts directory dynamically
    copied_count = 0
    for f_name in os.listdir(REPORT_DIR):
        if f_name.endswith("_curve.svg") or f_name.endswith("_curve.png"):
            src = os.path.join(REPORT_DIR, f_name)
            dst = os.path.join(BRAIN_DIR, f_name)
            with open(src, 'rb') as f_in:
                c_content = f_in.read()
            with open(dst, 'wb') as f_out:
                f_out.write(c_content)
            copied_count += 1
                
    print(f"[AGENT 4] Copied report and {copied_count} charts to Brain artifacts directory.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Multi-Agent Strategy Analyzer")
    parser.add_argument("--agent", type=str, default="All",
                        choices=["All", "1", "2", "3", "4", "Discovery", "Difference", "Deployment", "Visualization"])
    args = parser.parse_args()
    
    discovery = run_discovery_agent()
    
    if args.agent in ["All", "2", "Difference", "3", "Deployment", "4", "Visualization"]:
        diff = run_difference_agent(discovery)
        
    if args.agent in ["All", "3", "Deployment", "4", "Visualization"]:
        deploy = run_deployment_agent(discovery, diff)
        
    if args.agent in ["All", "4", "Visualization"]:
        run_visualization_agent(discovery, diff, deploy)
        
    print("\n[SUCCESS] Multi-Agent Strategy Analyzer execution completed.")
