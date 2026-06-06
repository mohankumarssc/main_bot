import re

filepath = r"C:\Users\sanaskri\Desktop\main_bot\AI agents\scratch\backtest_registry.md"

with open(filepath, "r", encoding="utf-8") as f:
    lines = f.readlines()

print("File read successfully. Total lines:", len(lines))

for idx, line in enumerate(lines):
    if re.search(r"Session|New York|NY|Range|Pillar", line, re.IGNORECASE):
        # Print matching lines with line numbers (1-indexed)
        # print(f"{idx+1}: {line.strip()}")
        pass

# Let's search for headers in the file to see the structure of backtest_registry.md
print("Headers in file:")
for idx, line in enumerate(lines):
    if line.startswith("#"):
        print(f"Line {idx+1}: {line.strip()}")
