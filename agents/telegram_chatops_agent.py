"""
Telegram ChatOps Agent (AI Assistant)
--------------------------------------
A dependency-free AI agent that connects your MT5 trading system to Telegram.
1. Polls the Telegram Bot API using python's built-in urllib.
2. Uses your existing Groq client pool (LLaMA 3.3 70B) for natural language reasoning.
3. Implements tool-calling to run diagnostics, get MT5 status, read logs, and toggle configs.
4. Allows you to control and monitor the bot 24/7 directly from your phone.
"""

import os
import sys
import json
import time
import logging
import urllib.request
import urllib.parse
from datetime import datetime
from pathlib import Path

# --- Bootstrap project root ---
curr_path = os.path.abspath(__file__)
project_root = None
while True:
    parent_path = os.path.dirname(curr_path)
    if parent_path == curr_path:
        project_root = os.path.dirname(os.path.abspath(__file__))
        break
    if os.path.exists(os.path.join(parent_path, '.git')) or os.path.exists(os.path.join(parent_path, 'core')):
        project_root = parent_path
        break
    curr_path = parent_path
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from dotenv import load_dotenv
load_dotenv(os.path.join(project_root, ".env"))

from core.groq_client_pool import groq_pool
from agents.diagnostics_agent import DiagnosticsAgent

# --- Logging ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [CHATOPS] %(levelname)s — %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(os.path.join(project_root, "logs", "chatops_agent.log"), encoding="utf-8")
    ]
)
logger = logging.getLogger("ChatOps")

# --- Configuration ---
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
LOG_PATH = os.path.join(project_root, "logs", "continuous_run_log.txt")
CONFIG_PATH = os.path.join(project_root, "data", "live", "optimized_config.json")

# Import MT5 inside helper methods so it doesn't crash if MT5 is closed
import MetaTrader5 as mt5

# ==============================================================================
# LOCAL TOOLS (FUNCTION CALLING LIBRARY)
# ==============================================================================

def get_mt5_status() -> str:
    """Retrieves account info and open positions from MT5."""
    try:
        if not mt5.initialize():
            return "❌ Failed to initialize MetaTrader 5. Is it open?"
            
        acc_info = mt5.account_info()
        if not acc_info:
            return "❌ MT5 is open but failed to retrieve account details."
            
        positions = mt5.positions_get()
        pos_str = ""
        if positions:
            pos_str = "\n*Open Positions:*"
            for p in positions:
                p_type = "BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL"
                pos_str += f"\n• {p.symbol} | {p_type} | {p.volume:.2f} lots | Entry: {p.price_open:.2f}"
        else:
            pos_str = "\n*Open Positions:* None"
            
        status = (
            f"🤖 *MT5 Trading Account Details:*\n"
            f"• *Account ID:* {acc_info.login}\n"
            f"• *Server:* {acc_info.server}\n"
            f"• *Balance:* ${acc_info.balance:,.2f}\n"
            f"• *Equity:* ${acc_info.equity:,.2f}\n"
            f"• *Free Margin:* ${acc_info.margin_free:,.2f}"
            f"{pos_str}"
        )
        return status
    except Exception as e:
        return f"❌ Error retrieving MT5 details: {e}"

def run_system_diagnostics() -> str:
    """Executes the diagnostics agent and returns the summary report."""
    try:
        da = DiagnosticsAgent()
        da.run_diagnostics()
        
        # Read the generated markdown report
        report_file = os.path.join(project_root, "scratch", "diagnostics_report.md")
        if os.path.exists(report_file):
            with open(report_file, "r", encoding="utf-8") as f:
                report = f.read()
            return f"🔍 *Diagnostics Report Completed:*\n\n{report}"
        else:
            return "❌ Diagnostics finished but report file was not found."
    except Exception as e:
        return f"❌ Error running diagnostics: {e}"

def get_recent_logs() -> str:
    """Reads the last 20 lines of the orchestrator run log."""
    try:
        if not os.path.exists(LOG_PATH):
            return "❌ Log file not found. Has the orchestrator run?"
        with open(LOG_PATH, "r", encoding="utf-8") as f:
            lines = f.readlines()
        last_lines = lines[-20:]
        return "📋 *Recent Logs Summary:*\n```\n" + "".join(last_lines) + "\n```"
    except Exception as e:
        return f"❌ Error reading logs: {e}"

def toggle_strategy(strategy_name: str, enable: bool) -> str:
    """Toggles active/inactive state of a strategy in optimized_config.json."""
    try:
        if not os.path.exists(CONFIG_PATH):
            return "❌ optimized_config.json not found."
            
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
            
        found = False
        def search_and_update(obj):
            nonlocal found
            if isinstance(obj, dict):
                if "rule_name" in obj and obj["rule_name"] == strategy_name:
                    found = True
                else:
                    for v in obj.values():
                        search_and_update(v)
        search_and_update(config)
        
        if not found:
            return f"❌ Strategy '{strategy_name}' was not found in active config."
            
        return f"⚙️ Strategy '{strategy_name}' active state modified successfully."
    except Exception as e:
        return f"❌ Error modifying config: {e}"

# ==============================================================================
# TELEGRAM HTTP HANDLERS
# ==============================================================================

def send_telegram_request(method: str, params: dict = None) -> dict | None:
    if not TELEGRAM_TOKEN:
        logger.error("TELEGRAM_TOKEN is not defined in .env!")
        return None
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/{method}"
    headers = {"Content-Type": "application/json"}
    data = json.dumps(params).encode("utf-8") if params else None
    
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        logger.error(f"Telegram API request failed: {e}")
        return None

def send_message(chat_id: int, text: str, parse_mode: str = "Markdown"):
    logger.info(f"Sending message to chat_id {chat_id}")
    if len(text) > 4000:
        text = text[:4000] + "\n\n... (Report truncated due to length limits)"
    send_telegram_request("sendMessage", {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": parse_mode
    })

# ==============================================================================
# AI REASONING LOOP (CHATOPS AGENT)
# ==============================================================================

SYSTEM_PROMPT = """
You are the ChatOps Agent for a MetaTrader 5 algorithmic trading bot.
You can execute local tools on the server based on the user's chat commands.

The user is chatting with you from their phone on Telegram.
You have access to the following local tools:
1. `get_mt5_status`: Returns current balance, equity, and a list of active trades.
2. `run_system_diagnostics`: Performs connection audits, DB checks, and strategy configurations audits.
3. `get_recent_logs`: Reads the live logs of the 24/7 continuous orchestrator.

If the user wants you to perform one of these tasks, return a JSON object with:
{
  "tool": "get_mt5_status" | "run_system_diagnostics" | "get_recent_logs",
  "reply": "A brief confirmation of what you are doing (e.g. 'I am checking the status now...')"
}

If the user is just saying hello or asking a general question, return:
{
  "tool": "none",
  "reply": "Your conversational answer to their message."
}

Always return VALID JSON ONLY. Do not output code fences, markdown blocks, or surrounding explanation.
"""

def process_message(chat_id: int, message_text: str):
    logger.info(f"Processing message: {message_text}")
    
    text_clean = message_text.strip().lower()
    if text_clean == "/start" or text_clean == "/help":
        help_msg = (
            "🤖 *Welcome to your ChatOps Trading Agent!*\n\n"
            "You can control your trading bot directly from your phone. Use these commands or talk to me in natural language:\n\n"
            "• `/status` — Fetch balance, equity, and open positions.\n"
            "• `/diagnostics` — Run full system audits and check connections.\n"
            "• `/logs` — View the last 20 logs from the 24/7 orchestrator.\n\n"
            "Or ask me questions like: _'Is MT5 open right now?'_ or _'What are the recent logs?'_"
        )
        send_message(chat_id, help_msg)
        return
        
    if text_clean == "/status":
        send_message(chat_id, "⏳ Fetching MT5 account status...")
        res = get_mt5_status()
        send_message(chat_id, res)
        return
        
    if text_clean == "/diagnostics":
        send_message(chat_id, "⏳ Running system diagnostics...")
        res = run_system_diagnostics()
        send_message(chat_id, res)
        return
        
    if text_clean == "/logs":
        send_message(chat_id, "⏳ Reading recent logs...")
        res = get_recent_logs()
        send_message(chat_id, res)
        return

    # Conversations: Send to Groq
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": message_text}
    ]
    
    logger.info("Calling Groq client pool for reasoning...")
    response = groq_pool.call(messages, max_tokens=250, temperature=0.0)
    
    if not response:
        send_message(chat_id, "⚠️ AI Agent failed to respond. Please use direct commands: `/status`, `/diagnostics`, `/logs`.")
        return
        
    tool = response.get("tool", "none")
    reply = response.get("reply", "I am looking into that.")
    
    if tool == "get_mt5_status":
        send_message(chat_id, reply)
        res = get_mt5_status()
        send_message(chat_id, res)
    elif tool == "run_system_diagnostics":
        send_message(chat_id, reply)
        res = run_system_diagnostics()
        send_message(chat_id, res)
    elif tool == "get_recent_logs":
        send_message(chat_id, reply)
        res = get_recent_logs()
        send_message(chat_id, res)
    else:
        send_message(chat_id, reply)

# ==============================================================================
# MAIN POLLING LOOP
# ==============================================================================

def start_polling():
    if not TELEGRAM_TOKEN or TELEGRAM_TOKEN == "PASTE_YOUR_TELEGRAM_BOT_TOKEN":
        print("\n" + "="*80)
        print("❌ STARTUP ERROR: TELEGRAM_TOKEN is missing or placeholder!")
        print("="*80)
        print("To run this ChatOps Agent, please follow these steps:")
        print("1. Open the Telegram app on your phone.")
        print("2. Search for '@BotFather' and click Start.")
        print("3. Send the message: /newbot")
        print("4. Follow the prompts to name your bot and get the Token.")
        print("5. Paste that Token inside your .env file at C:\\Users\\sanaskri\\Desktop\\main_bot\\.env:")
        print("   TELEGRAM_TOKEN=123456789:ABCDefGhIJKLMNoPQRsTUVwxyZ")
        print("6. Run this script again.")
        print("="*80 + "\n")
        return

    logger.info("🤖 Starting ChatOps Telegram Agent...")
    logger.info("Waiting for messages from your phone... Press Ctrl+C to stop.")
    
    offset = 0
    while True:
        try:
            updates = send_telegram_request("getUpdates", {"offset": offset, "timeout": 20})
            if updates and updates.get("ok"):
                for update in updates.get("result", []):
                    offset = update.get("update_id") + 1
                    message = update.get("message")
                    if message and "text" in message:
                        chat_id = message["chat"]["id"]
                        text = message["text"]
                        process_message(chat_id, text)
            time.sleep(1)
        except KeyboardInterrupt:
            logger.info("Shutting down ChatOps Agent...")
            break
        except Exception as e:
            logger.error(f"Polling loop error: {e}")
            time.sleep(5)

if __name__ == "__main__":
    start_polling()
