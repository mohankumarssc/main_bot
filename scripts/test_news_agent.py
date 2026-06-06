import os
import urllib.request
import xml.etree.ElementTree as ET
import json
import requests
from pathlib import Path
from dotenv import load_dotenv

# Load env variables
load_dotenv(Path(__file__).parent.parent / ".env")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "llama-3.3-70b-versatile"

def fetch_macro_news():
    print("Fetching global macro and crypto news from Google News RSS (Free Feed)...")
    # Search query for key macro market drivers: bitcoin, gold, oil, war, geopolitics, inflation
    query = "bitcoin+OR+gold+OR+oil+price+OR+inflation+OR+geopolitics+OR+war"
    url = f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
    
    req = urllib.request.Request(
        url, 
        headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
    )
    
    try:
        with urllib.request.urlopen(req) as response:
            xml_data = response.read()
        
        root = ET.fromstring(xml_data)
        headlines = []
        for item in root.findall('.//item')[:15]:  # Get top 15 news items
            title = item.find('title').text
            # Clean headline from publisher suffix (e.g. "- Reuters")
            if " - " in title:
                title = title.rsplit(" - ", 1)[0]
            headlines.append(title)
        return headlines
    except Exception as e:
        print(f"Error fetching news: {e}")
        return []

def analyze_news_sentiment(headlines):
    if not headlines:
        print("No headlines found to analyze.")
        return None
        
    if not GROQ_API_KEY:
        print("Error: No GROQ_API_KEY found in .env file.")
        return None

    print(f"Sending {len(headlines)} headlines to Groq (Llama 3.3) for Macro Analysis...")
    
    # Construct prompt
    headlines_str = "\n".join([f"- {h}" for h in headlines])
    
    prompt = f"""
You are an expert global macro hedge fund trader and geopolitical analyst.
Analyze the following recent headlines for macro shocks, geopolitical escalations (e.g. war, Russia/Iran news), commodity disruptions (e.g. Oil price spikes), inflation concerns, or regulatory bans/legal developments that affect Bitcoin (BTC) and Gold (Gold is a safe-haven asset, BTC is a volatile risk-on/sometimes inflation hedge asset).

HEADLINES:
{headlines_str}

Evaluate the net sentiment impact on:
1. XAUUSD (Gold)
2. BTCUSD (Bitcoin)

Also determine a 'risk_multiplier' (from 0.0 to 1.0). If there is a massive geopolitical escalation (e.g. war breaks out, supply chains collapse, oil surges) or high regulatory danger, set the risk_multiplier low (e.g. 0.2 to 0.5) to instruct our trading bot to scale down position sizes and protect capital. If the macro environment is normal/calm, set it to 1.0.

Provide your output ONLY as a valid JSON object matching this structure exactly (no extra text or markdown formatting outside of the JSON):
{{
  "xau_sentiment": "BULLISH" | "BEARISH" | "NEUTRAL",
  "btc_sentiment": "BULLISH" | "BEARISH" | "NEUTRAL",
  "risk_multiplier": float,
  "key_findings": "2-3 sentences explaining the core macro themes and why they impact Gold/BTC",
  "gold_bias_reason": "Explanation for Gold rating",
  "btc_bias_reason": "Explanation for BTC rating"
}}
"""

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {GROQ_API_KEY}"
    }
    
    body = {
        "model": GROQ_MODEL,
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.1,
        "max_tokens": 500,
        "response_format": {"type": "json_object"}
    }
    
    try:
        resp = requests.post(GROQ_URL, headers=headers, json=body, timeout=30)
        resp.raise_for_status()
        
        result_json = resp.json()["choices"][0]["message"]["content"]
        # Parse JSON to verify correctness
        parsed = json.loads(result_json)
        return parsed
    except Exception as e:
        print(f"Error querying Groq: {e}")
        return None

def main():
    headlines = fetch_macro_news()
    if headlines:
        print("\nFetched Headlines:")
        for idx, h in enumerate(headlines, 1):
            print(f"{idx}. {h}")
        print("\n" + "="*50 + "\n")
        
        analysis = analyze_news_sentiment(headlines)
        if analysis:
            print("=== LLM GEOPOLITICAL & MACRO ANALYSIS ===")
            print(json.dumps(analysis, indent=2))
        else:
            print("Analysis failed.")
    else:
        print("Failed to fetch headlines.")

if __name__ == "__main__":
    main()
