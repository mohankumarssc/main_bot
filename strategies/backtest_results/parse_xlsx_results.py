import openpyxl
import os
import json

def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    file_path = os.path.join(script_dir, "optimazation result.xlsx")
    if not os.path.exists(file_path):
        print(f"Error: {file_path} not found.")
        return
    
    wb = openpyxl.load_workbook(file_path, data_only=True)
    sheet = wb["Scorecard (With ATR)"]
    
    # Extract headers
    headers = [cell.value for cell in sheet[1]]
    print("Headers found:", headers)
    
    # Map column names to 0-based indices
    header_map = {}
    for idx, h in enumerate(headers):
        if h:
            header_map[h.strip()] = idx
            
    # Required columns
    name_idx = header_map.get("Strategy Name", 1)
    symbol_idx = header_map.get("Symbol", 2)
    tf_idx = header_map.get("Timeframe", 3)
    profit_idx = header_map.get("Net Profit ($)", 8)
    win_idx = header_map.get("Win Rate %", 7)
    sharpe_idx = header_map.get("Sharpe Ratio", 11)
    status_idx = header_map.get("Status", 15)
    rule_idx = header_map.get("Bot Rule Name / Class", 18)
    
    groups = {}
    
    for row in list(sheet.iter_rows(values_only=True))[1:]:
        if not row or row[0] is None:
            continue
        
        status = str(row[status_idx]).strip() if row[status_idx] is not None else "UNKNOWN"
        strategy = {
            "row": row[0],
            "name": row[name_idx],
            "symbol": row[symbol_idx],
            "timeframe": row[tf_idx],
            "profit": row[profit_idx],
            "win_rate": row[win_idx],
            "sharpe": row[sharpe_idx],
            "status": status,
            "rule": row[rule_idx]
        }
        
        if status not in groups:
            groups[status] = []
        groups[status].append(strategy)
        
    # Write Markdown Report
    output_md = os.path.join(script_dir, "optimization_breakdown.md")
    with open(output_md, "w", encoding="utf-8") as f:
        f.write("# Optimization Results Summary\n\n")
        f.write(f"Analyzed Excel file: `{file_path}`\n\n")
        
        # Summary counts
        f.write("## Status Summary Counts\n")
        total_strategies = 0
        for status, strats in sorted(groups.items()):
            f.write(f"- **{status}**: {len(strats)} strategies\n")
            total_strategies += len(strats)
        f.write(f"- **Total Strategies**: {total_strategies}\n\n")
        
        # Detailed Tables per group
        for status, strats in sorted(groups.items()):
            f.write(f"## 📋 Status: {status} ({len(strats)} strategies)\n\n")
            f.write("| Row | Symbol | TF | Strategy Name | Net Profit | Win Rate | Sharpe | Bot Rule Name |\n")
            f.write("| :---: | :---: | :---: | :--- | :---: | :---: | :---: | :--- |\n")
            for s in strats:
                profit_str = f"${s['profit']:.2f}" if isinstance(s['profit'], (int, float)) else str(s['profit'])
                win_str = f"{s['win_rate']:.2f}%" if isinstance(s['win_rate'], (int, float)) else str(s['win_rate'])
                sharpe_str = f"{s['sharpe']:.3f}" if isinstance(s['sharpe'], (int, float)) else str(s['sharpe'])
                f.write(f"| {s['row']} | {s['symbol']} | {s['timeframe']} | {s['name']} | {profit_str} | {win_str} | {sharpe_str} | `{s['rule']}` |\n")
            f.write("\n")
            
    print(f"Successfully generated {output_md}")

if __name__ == "__main__":
    main()
