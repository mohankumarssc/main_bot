"""
groq_client_pool.py
====================
Dual Groq API Key Failover Client Pool.

Provides a singleton `groq_pool` that:
1. Tries the PRIMARY key (GROQ_API_KEY) on every call
2. On 429, blocks primary for 60s and retries with SECONDARY (SEGANT_KEY)
3. If BOTH keys are rate-limited, returns None (caller keeps last saved config)
4. Logs which key was used on every successful call
5. Never raises uncaught exceptions
"""

import os
import sys
import time
import json
import logging
import requests
from pathlib import Path

# ── Bootstrap project root ────────────────────────────────────────────────────
curr_path = os.path.abspath(__file__)
project_root = None
while True:
    parent_path = os.path.dirname(curr_path)
    if parent_path == curr_path:
        project_root = os.path.dirname(os.path.abspath(__file__))
        break
    if (os.path.exists(os.path.join(parent_path, '.git')) or
        os.path.exists(os.path.join(parent_path, 'core')) or
        os.path.exists(os.path.join(parent_path, 'config', 'paths.py'))):
        project_root = parent_path
        break
    curr_path = parent_path
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from dotenv import load_dotenv

# ── Load .env ─────────────────────────────────────────────────────────────────
load_dotenv(os.path.join(project_root, ".env"))

# ── Logging ───────────────────────────────────────────────────────────────────
log_dir = os.path.join(project_root, "logs")
os.makedirs(log_dir, exist_ok=True)

logging.basicConfig(
    filename=os.path.join(log_dir, "groq_client_pool.log"),
    level=logging.INFO,
    format="%(asctime)s [GROQ-POOL] %(levelname)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
log = logging.getLogger("GroqClientPool")

# ── Constants ─────────────────────────────────────────────────────────────────
GROQ_URL   = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "llama-3.3-70b-versatile"
COOLDOWN_SECONDS = 60  # Block a key for 60s after a 429


class GroqClientPool:
    """
    Dual-key Groq API client with automatic failover.
    
    Usage:
        from core.groq_client_pool import groq_pool
        result = groq_pool.call(messages=[{"role": "user", "content": "..."}])
        if result is None:
            # Both keys rate-limited or error — keep existing config
            pass
    """

    def __init__(self):
        self._primary_key   = os.getenv("GROQ_API_KEY", "")
        self._secondary_key = os.getenv("SEGANT_KEY", "")

        # Track cooldown expiry timestamps (epoch seconds)
        self._primary_blocked_until   = 0.0
        self._secondary_blocked_until = 0.0

        # Stats
        self._call_count = 0
        self._primary_successes = 0
        self._secondary_successes = 0
        self._total_failures = 0

        if not self._primary_key:
            log.warning("GROQ_API_KEY not found in .env — primary key unavailable")
        if not self._secondary_key:
            log.warning("SEGANT_KEY not found in .env — secondary/backup key unavailable")

        available = sum([bool(self._primary_key), bool(self._secondary_key)])
        log.info(f"GroqClientPool initialized with {available}/2 API keys available")

    def _is_key_available(self, key: str, blocked_until: float) -> bool:
        """Check if a key exists and is not currently in cooldown."""
        if not key or key in ("PASTE_YOUR_KEY_HERE", ""):
            return False
        return time.time() >= blocked_until

    def _make_request(self, key: str, key_name: str, messages: list,
                      model: str, max_tokens: int, temperature: float,
                      response_format: dict = None) -> dict | None:
        """
        Make a single Groq API request with a specific key.
        
        Returns:
            dict with parsed response on success
            None on failure
            
        Raises:
            _RateLimited if 429 encountered
        """
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key}"
        }
        body = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format:
            body["response_format"] = response_format

        try:
            resp = requests.post(GROQ_URL, headers=headers, json=body, timeout=30)

            if resp.status_code == 429:
                log.warning(f"[{key_name}] 429 Rate Limited — blocking for {COOLDOWN_SECONDS}s")
                raise _RateLimited(key_name)

            if resp.status_code == 503:
                log.warning(f"[{key_name}] 503 Service Unavailable")
                return None

            resp.raise_for_status()

            raw_text = (resp.json()
                        .get("choices", [{}])[0]
                        .get("message", {})
                        .get("content", "{}"))

            # Strip markdown fences if present
            raw_text = raw_text.strip()
            if raw_text.startswith("```"):
                raw_text = raw_text.split("```")[1]
                if raw_text.startswith("json"):
                    raw_text = raw_text[4:]
                raw_text = raw_text.strip()

            parsed = json.loads(raw_text)
            log.info(f"[{key_name}] ✅ Successful Groq call (model={model}, tokens={max_tokens})")
            return parsed

        except _RateLimited:
            raise  # Re-raise for the caller to handle
        except json.JSONDecodeError as e:
            log.error(f"[{key_name}] JSON parse error: {e} | Raw: {raw_text[:200] if 'raw_text' in dir() else 'N/A'}")
            return None
        except requests.exceptions.RequestException as e:
            log.error(f"[{key_name}] Request failed: {e}")
            return None
        except Exception as e:
            log.error(f"[{key_name}] Unexpected error: {e}")
            return None

    def call(self, messages: list, model: str = None, max_tokens: int = 500,
             temperature: float = 0.1, response_format: dict = None) -> dict | None:
        """
        Make a Groq API call with dual-key failover.
        
        Args:
            messages:        Chat messages list [{"role": "user", "content": "..."}]
            model:           Groq model name (default: llama-3.3-70b-versatile)
            max_tokens:      Max response tokens (default: 500)
            temperature:     Sampling temperature (default: 0.1)
            response_format: Optional response format dict (e.g. {"type": "json_object"})
            
        Returns:
            Parsed JSON dict on success, or None if both keys fail.
        """
        if model is None:
            model = GROQ_MODEL

        self._call_count += 1
        now = time.time()

        # ── Try PRIMARY key first ─────────────────────────────────────────
        if self._is_key_available(self._primary_key, self._primary_blocked_until):
            try:
                result = self._make_request(
                    self._primary_key, "PRIMARY", messages,
                    model, max_tokens, temperature, response_format
                )
                if result is not None:
                    self._primary_successes += 1
                    return result
            except _RateLimited:
                self._primary_blocked_until = now + COOLDOWN_SECONDS
                log.info(f"[PRIMARY] Blocked until {time.strftime('%H:%M:%S', time.localtime(self._primary_blocked_until))}")
        else:
            remaining = max(0, self._primary_blocked_until - now)
            log.info(f"[PRIMARY] Still in cooldown ({remaining:.0f}s remaining) — skipping")

        # ── Fallback to SECONDARY key ─────────────────────────────────────
        if self._is_key_available(self._secondary_key, self._secondary_blocked_until):
            try:
                result = self._make_request(
                    self._secondary_key, "SECONDARY", messages,
                    model, max_tokens, temperature, response_format
                )
                if result is not None:
                    self._secondary_successes += 1
                    return result
            except _RateLimited:
                self._secondary_blocked_until = now + COOLDOWN_SECONDS
                log.info(f"[SECONDARY] Blocked until {time.strftime('%H:%M:%S', time.localtime(self._secondary_blocked_until))}")
        else:
            remaining = max(0, self._secondary_blocked_until - now)
            log.info(f"[SECONDARY] Still in cooldown ({remaining:.0f}s remaining) — skipping")

        # ── Both keys failed ──────────────────────────────────────────────
        self._total_failures += 1
        log.warning(
            f"⚠️ DUAL KEY FAILURE — Both keys exhausted or rate-limited. "
            f"Returning None. Stats: primary={self._primary_successes}, "
            f"secondary={self._secondary_successes}, failures={self._total_failures}"
        )
        return None

    def get_stats(self) -> dict:
        """Return pool usage statistics."""
        return {
            "total_calls": self._call_count,
            "primary_successes": self._primary_successes,
            "secondary_successes": self._secondary_successes,
            "total_failures": self._total_failures,
            "primary_available": self._is_key_available(self._primary_key, self._primary_blocked_until),
            "secondary_available": self._is_key_available(self._secondary_key, self._secondary_blocked_until),
        }


class _RateLimited(Exception):
    """Internal exception for 429 rate limit responses."""
    def __init__(self, key_name: str):
        self.key_name = key_name
        super().__init__(f"{key_name} key rate-limited (429)")


# ══════════════════════════════════════════════════════════════════════════════
# SINGLETON — import this from anywhere:
#   from core.groq_client_pool import groq_pool
# ══════════════════════════════════════════════════════════════════════════════
groq_pool = GroqClientPool()
