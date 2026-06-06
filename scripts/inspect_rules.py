import json
import os

path = r"c:\Users\sanaskri\Desktop\main_bot\AI agents\trading_agents\results\mined_rules.json"
if os.path.exists(path):
    with open(path, "r") as f:
        data = json.load(f)
    print("Type of data:", type(data))
    if isinstance(data, dict):
        print("Keys:", list(data.keys()))
        for k, v in list(data.items())[:2]:
            print(f"Key {k} type: {type(v)}")
            if isinstance(v, list) and len(v) > 0:
                print(f"Sample rule under {k}:", json.dumps(v[0], indent=2))
    elif isinstance(data, list):
        print("Length:", len(data))
        if len(data) > 0:
            print("Sample rule:", json.dumps(data[0], indent=2))
else:
    print("File not found")
