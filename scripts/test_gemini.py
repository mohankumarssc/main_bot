"""Debug router using its EXACT prompt and settings."""
import requests, json, os
from dotenv import load_dotenv
load_dotenv(".env")
key = os.getenv("GEMINI_API_KEY")

perf_summary = "no_data"
prompt = (
    f"Data: {perf_summary}. "
    f"wr<40=SWITCH,wr>60=KEEP,trades<3=KEEP,pnl<-50=SWITCH+LOW. "
    f'Output JSON: {{"XAU":{{"a":"KEEP","r":"TREND","rl":"MEDIUM"}},'
    f'"BTC":{{"a":"KEEP","r":"RANGE","rl":"LOW"}},'
    f'"DXY":{{"a":"KEEP","r":"CHOPPY","rl":"LOW"}}}}'
)
print(f"Prompt ({len(prompt)} chars):\n{prompt}\n")

url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
headers = {"Content-Type": "application/json", "X-goog-api-key": key}
body = {
    "contents": [{"parts": [{"text": prompt}]}],
    "generationConfig": {
        "temperature": 0.1,
        "maxOutputTokens": 120,
        "responseMimeType": "application/json"
    }
}
r = requests.post(url, headers=headers, json=body, timeout=30)
print("Status:", r.status_code)
data = r.json()

usage = data.get("usageMetadata", {})
print(f"Tokens: prompt={usage.get('promptTokenCount','?')} response={usage.get('candidatesTokenCount','?')} total={usage.get('totalTokenCount','?')}")

raw = (data.get("candidates", [{}])[0]
           .get("content", {})
           .get("parts", [{}])[0]
           .get("text", "NO TEXT"))
print(f"Raw: {repr(raw[:300])}")

try:
    parsed = json.loads(raw)
    print("\nSUCCESS! Parsed:", json.dumps(parsed, indent=2))
except Exception as e:
    print(f"Parse error: {e}")
    # Show full API response for diagnosis
    print("\nFull API response:")
    print(json.dumps(data, indent=2)[:1000])
