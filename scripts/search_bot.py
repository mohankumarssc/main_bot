import os

keywords = ["AMT", "Auction", "Model 1", "Model 2", "Model_1", "Model_2", "order_flow", "order flow"]
matches = {}

for root, dirs, files in os.walk("."):
    for file in files:
        if file.endswith(".py"):
            path = os.path.join(root, file)
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    lines = f.readlines()
                for idx, line in enumerate(lines):
                    for kw in keywords:
                        if kw.lower() in line.lower():
                            if path not in matches:
                                matches[path] = []
                            matches[path].append((idx + 1, kw, line.strip()))
                            break
            except Exception as e:
                pass

print(f"Searched {sum(len(files) for _, _, files in os.walk('.'))} files. Matches found in {len(matches)} files:")
for path, match_list in matches.items():
    print(f"\nFile: {path} (total {len(match_list)} matches)")
    for idx, kw, content in match_list[:5]:
        print(f"  Line {idx} ({kw}): {content}")
    if len(match_list) > 5:
        print(f"  ... and {len(match_list) - 5} more")
