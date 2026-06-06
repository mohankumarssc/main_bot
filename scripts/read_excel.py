import pandas as pd
import os

excel_path = "Master_Backtest_Registry.xlsx"

if os.path.exists(excel_path):
    xl = pd.ExcelFile(excel_path)
    df = xl.parse('Master Strategy Registry')
    pd.set_option('display.max_rows', None)
    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', 1000)
    
    # Let's see what columns are in the dataframe
    print("Columns in sheet:", df.columns.tolist())
    
    # Filter for active/deployed/deployable strategies
    active_df = df[df['Status'].str.contains('ACTIVE|Deployed|Deployable', case=False, na=False)]
    print("\n--- Active/Deployable Strategies ---")
    cols_to_print = ['Strategy Name', 'Status']
    # Let's dynamically add other common columns if they exist
    for col in ['Symbol', 'Net Profit', 'Win Rate', 'Profit Factor', 'Drawdown']:
        if col in df.columns:
            cols_to_print.append(col)
    print(active_df[cols_to_print])
else:
    print("Excel file not found!")
