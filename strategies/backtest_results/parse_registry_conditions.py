import openpyxl
import os

def main():
    # Try to locate Master_Backtest_Registry.xlsx
    script_dir = os.path.dirname(os.path.abspath(__file__))
    file_path = os.path.join(script_dir, "Master_Backtest_Registry.xlsx")
    
    if not os.path.exists(file_path):
        # Fallback to parent directories
        file_path = os.path.abspath(os.path.join(script_dir, "..", "Master_Backtest_Registry.xlsx"))
        if not os.path.exists(file_path):
            file_path = os.path.abspath(os.path.join(script_dir, "..", "..", "Master_Backtest_Registry.xlsx"))
            if not os.path.exists(file_path):
                print("Error: Master_Backtest_Registry.xlsx not found.")
                return
                
    print(f"Loading registry from: {file_path}")
    wb = openpyxl.load_workbook(file_path, data_only=True)
    sheet = wb["Master Strategy Registry"]
    
    rows = list(sheet.iter_rows(values_only=True))
    headers = [cell for cell in rows[0]]
    print("Headers:", headers)
    
    header_map = {h.strip(): idx for idx, h in enumerate(headers) if h}
    
    name_idx = header_map.get("Strategy Name", 0)
    symbol_idx = header_map.get("Symbol", 1)
    tf_idx = header_map.get("Timeframe", 2)
    logic_idx = header_map.get("Core Logic & Rules", 3)
    status_idx = header_map.get("Status", 12)
    rule_idx = header_map.get("Bot Rule Name / Class", 15)
    
    output_md = os.path.join(script_dir, "registry_conditions.md")
    with open(output_md, "w", encoding="utf-8") as f:
        f.write("# Master Registry Strategy Conditions\n\n")
        f.write("| Row | Symbol | TF | Strategy Name | Status | Bot Rule Name | Core Logic & Rules |\n")
        f.write("| :---: | :---: | :---: | :--- | :---: | :---: | :--- |\n")
        
        for idx, row in enumerate(rows[1:], 2):
            if not row or row[name_idx] is None:
                continue
            
            name = row[name_idx]
            symbol = row[symbol_idx]
            tf = row[tf_idx]
            logic = row[logic_idx] if row[logic_idx] else ""
            status = row[status_idx] if row[status_idx] else ""
            rule = row[rule_idx] if row[rule_idx] else "—"
            
            # clean logic for markdown
            logic_clean = str(logic).replace("\n", " ").replace("|", "\\|")
            
            f.write(f"| {idx} | {symbol} | {tf} | {name} | {status} | `{rule}` | {logic_clean} |\n")
            
    print(f"Successfully generated {output_md}")

if __name__ == "__main__":
    main()
