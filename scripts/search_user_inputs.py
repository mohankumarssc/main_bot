import json

transcript_path = r"C:\Users\sanaskri\.gemini\antigravity-ide\brain\34b6b978-f5e5-4a6b-b017-52e7d74ad672\.system_generated\logs\transcript.jsonl"

with open(transcript_path, 'r', encoding='utf-8') as f:
    for idx, line in enumerate(f):
        try:
            step = json.loads(line)
            source = step.get("source", "")
            step_type = step.get("type", "")
            content = step.get("content", "")
            
            # Check if this is a user input step
            if source == "USER_EXPLICIT" or step_type == "USER_INPUT":
                content_lower = content.lower()
                if "atr" in content_lower or "multiplier" in content_lower or "profit" in content_lower:
                    print(f"User Msg at Step {idx}:")
                    print(content)
                    print("="*60)
        except Exception as e:
            pass
