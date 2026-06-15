"""
news_sentiment_agent.py
=======================
AGENT 7: GEOPOLITICAL & MACRO NEWS SENTIMENT AGENT
Fetches global macro news via Google News RSS (Free) and runs NLP sentiment analysis
via Groq Llama 3.3 70B to detect geopolitical risks and trade directional bias.
"""

import os
import json
import urllib.request
import xml.etree.ElementTree as ET
import requests
import logging
from pathlib import Path
from dotenv import load_dotenv

# Setup logs
logging.basicConfig(level=logging.INFO, format='%(asctime)s [NEWS-AGENT] %(levelname)s — %(message)s')
log = logging.getLogger("NewsSentimentAgent")

# Pathing
AGENT_DIR = Path(__file__).parent
BASE_DIR = AGENT_DIR.parent

try:
    import sys
    sys.path.insert(0, str(BASE_DIR))
    from config.paths import PATHS
    SENTIMENT_JSON = Path(PATHS.get("news_sentiment"))
except Exception as e:
    log.warning(f"Could not load PATHS from config.paths: {e}. Falling back to default data/live/news_sentiment.json")
    SENTIMENT_JSON = BASE_DIR / "data" / "live" / "news_sentiment.json"

try:
    SENTIMENT_JSON.parent.mkdir(parents=True, exist_ok=True)
except Exception as e:
    log.error(f"Failed to create parent directory for news sentiment JSON: {e}")

# Load Env
load_dotenv(BASE_DIR / ".env")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_URL     = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL   = "llama-3.3-70b-versatile"

class NewsSentimentAgent:
    def __init__(self):
        pass

    def fetch_headlines(self) -> list:
        log.info("Fetching headlines from Google News RSS...")
        query = "bitcoin+OR+gold+OR+oil+price+OR+inflation+OR+geopolitics+OR+war"
        url = f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
        
        req = urllib.request.Request(
            url, 
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        )
        
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                xml_data = response.read()
            
            root = ET.fromstring(xml_data)
            headlines = []
            for item in root.findall('.//item')[:15]:
                title = item.find('title').text
                if " - " in title:
                    title = title.rsplit(" - ", 1)[0]
                headlines.append(title)
            log.info(f"Successfully retrieved {len(headlines)} headlines.")
            return headlines
        except Exception as e:
            log.error(f"Error fetching RSS news: {e}")
            return []

    def analyze_sentiment(self, headlines: list) -> dict:
        if not headlines:
            log.warning("No headlines available for analysis. Defaulting to neutral/safe metrics.")
            return {
                "btc_sentiment_score": 0.0,
                "btc_impact_weight": 0.0,
                "xau_sentiment_score": 0.0,
                "xau_impact_weight": 0.0,
                "risk_multiplier": 1.0,
                "key_findings": "No recent headlines could be retrieved; default neutral values applied."
            }
            
        if not GROQ_API_KEY:
            log.error("GROQ_API_KEY is not defined in the environment!")
            return {
                "btc_sentiment_score": 0.0,
                "btc_impact_weight": 0.0,
                "xau_sentiment_score": 0.0,
                "xau_impact_weight": 0.0,
                "risk_multiplier": 1.0,
                "key_findings": "GROQ API Key missing; defaulted to neutral."
            }

        log.info("Analyzing headlines with Groq (Llama 3.3 70B)...")
        headlines_str = "\n".join([f"- {h}" for h in headlines])
        
        prompt = f"""
You are an expert global macro hedge fund trader and geopolitical analyst.
Analyze the following recent headlines for macro shocks, geopolitical risk (war, Iran/Russia conflicts), oil shocks, inflation spikes, or country bans/regulations affecting Bitcoin (BTC) and Gold (XAU).

HEADLINES:
{headlines_str}

Evaluate the sentiment impact on XAU and BTC.
1. Determine `btc_sentiment_score` and `xau_sentiment_score` from -1.0 (extremely bearish/dangerous) to +1.0 (extremely bullish/supportive).
2. Determine `btc_impact_weight` and `xau_impact_weight` from 0.0 (no impact/noise) to 1.0 (extremely high significance/systemic shock, e.g. war outbreak, energy crisis, macro regulation).
3. Determine `risk_multiplier` (0.0 to 1.0) representing global risk state. Scale down (0.2 to 0.5) during major macro crisis, or keep at 1.0 for calm environments.

Output ONLY a raw JSON object (do not wrap in ```json or other formatting):
{{
  "btc_sentiment_score": float,
  "btc_impact_weight": float,
  "xau_sentiment_score": float,
  "xau_impact_weight": float,
  "risk_multiplier": float,
  "key_findings": "Brief explanation of the core geopolitical / macro context",
  "gold_bias_reason": "Gold sentiment rationale",
  "btc_bias_reason": "BTC sentiment rationale"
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
            content = resp.json()["choices"][0]["message"]["content"].strip()
            
            # Unpack formatting if the LLM output wrapped it despite instructions
            if content.startswith("```"):
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
            
            data = json.loads(content)
            
            # Sanitize and validate fields
            data["btc_sentiment_score"] = max(-1.0, min(float(data.get("btc_sentiment_score", 0.0)), 1.0))
            data["btc_impact_weight"] = max(0.0, min(float(data.get("btc_impact_weight", 0.0)), 1.0))
            data["xau_sentiment_score"] = max(-1.0, min(float(data.get("xau_sentiment_score", 0.0)), 1.0))
            data["xau_impact_weight"] = max(0.0, min(float(data.get("xau_impact_weight", 0.0)), 1.0))
            data["risk_multiplier"] = max(0.0, min(float(data.get("risk_multiplier", 1.0)), 1.0))
            
            log.info("Analysis completed successfully.")
            return data
        except Exception as e:
            log.error(f"Error querying Groq: {e}")
            return {
                "btc_sentiment_score": 0.0,
                "btc_impact_weight": 0.0,
                "xau_sentiment_score": 0.0,
                "xau_impact_weight": 0.0,
                "risk_multiplier": 1.0,
                "key_findings": f"Groq query failed: {e}"
            }

    def run_update(self) -> dict:
        headlines = self.fetch_headlines()
        analysis = self.analyze_sentiment(headlines)
        
        try:
            with open(SENTIMENT_JSON, "w", encoding="utf-8") as f:
                json.dump(analysis, f, indent=2, ensure_ascii=False)
            log.info(f"Sentiment matrix updated at: {SENTIMENT_JSON}")
        except Exception as e:
            log.error(f"Failed to write news sentiment JSON: {e}")
            
        return analysis

def run():
    agent = NewsSentimentAgent()
    agent.run_update()

if __name__ == "__main__":
    run()
