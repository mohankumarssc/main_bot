import json

transcript_path = r"C:\Users\sanaskri\.gemini\antigravity-ide\brain\34b6b978-f5e5-4a6b-b017-52e7d74ad672\.system_generated\logs\transcript.jsonl"

print("Searching full transcript for 'atr' or 'multiplier':")
with open(transcript_path, 'r', encoding='utf-8') as f:
    for idx, line in enumerate(f):
        try:
            step = json.loads(line)
            content = step.get("content", "")
            if not content:
                continue
            content_lower = content.lower()
            if "atr" in content_lower or "multiplier" in content_lower:
                source = step.get("source", "")
                step_type = step.get("type", "")
                speaker = "USER" if (source == "USER_EXPLICIT" or step_type == "USER_INPUT") else "AGENT"
                # Print index, speaker, and first 150 chars of content
                snippet = content[:200].replace('\n', ' ')
                print(f"Step {idx:4d} | {speaker:5s} | {snippet}")
        except Exception as e:
            pass
