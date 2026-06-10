import json

transcript_path = r"C:\Users\sanaskri\.gemini\antigravity-ide\brain\34b6b978-f5e5-4a6b-b017-52e7d74ad672\.system_generated\logs\transcript.jsonl"

print("Searching transcript for ATR / multiplier references:")
with open(transcript_path, 'r', encoding='utf-8') as f:
    for idx, line in enumerate(f):
        try:
            step = json.loads(line)
            content = step.get("content", "")
            if not content:
                continue
            
            # If it's user input
            is_user = step.get("source") == "USER_EXPLICIT" or step.get("type") == "USER_INPUT"
            
            if "atr" in content.lower() or "multiplier" in content.lower():
                speaker = "USER" if is_user else "AGENT"
                print(f"--- Step {idx} ({speaker}) ---")
                print(content[:500])
                print("-" * 50)
        except Exception as e:
            pass
