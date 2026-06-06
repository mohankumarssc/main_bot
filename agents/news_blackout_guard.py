"""
============================================================
  NEWS BLACKOUT GUARD
  ----------------------------------------------------------
  Fetches the ForexFactory economic calendar (this week + next week).
  Blocks new trade entries 30 minutes before and 30 minutes after
  any HIGH-impact event for currencies that affect BTCUSD and XAUUSD.

  Data source : https://nfs.faireconomy.media/ff_calendar_thisweek.json
                https://nfs.faireconomy.media/ff_calendar_nextweek.json
  Auth        : None — completely free, no API key required.
  Refresh     : Automatically re-fetches once every 6 hours.
============================================================
"""
import json
import logging
import sys
import time
import os
from datetime import datetime, timezone, timedelta
from typing import Optional
import urllib.request
import urllib.error

logger = logging.getLogger("NewsBlackoutGuard")

# ── Countries whose HIGH-impact events can move BTC and Gold ─────────────────
# USD  → directly prices both BTCUSD and XAUUSD (most important)
# AUD  → Australia = world's 2nd largest gold producer; AUD CPI moves Gold
# CNY  → China is world's largest gold consumer; CNY PMI moves Gold
RELEVANT_COUNTRIES = {"USD", "AUD", "CNY"}

# ── How long before / after an event to block trading (minutes) ───────────────
# Blackout period is 30 mins before and 30 mins after a high impact event
BLACKOUT_MINUTES_BEFORE = 30
BLACKOUT_MINUTES_AFTER  = 30

# ── How often to refresh the calendar from ForexFactory (seconds) ─────────────
REFRESH_INTERVAL_SECONDS = 6 * 3600   # 6 hours

# ── ForexFactory calendar endpoints ───────────────────────────────────────────
FF_URLS = [
    "https://nfs.faireconomy.media/ff_calendar_thisweek.json",
    "https://nfs.faireconomy.media/ff_calendar_nextweek.json",
]


class NewsBlackoutGuard:
    """
    Fetches the ForexFactory weekly calendar and exposes a single method:
        is_blackout_now(symbol) -> bool

    Returns True if the current UTC time falls within a blackout window
    around a HIGH-impact event relevant to the given symbol.
    """

    def __init__(self):
        self._events: list = []
        self._last_refresh: float = 0.0
        
        # Path to persistent local cache file
        self.cache_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
        self.cache_file = os.path.join(self.cache_dir, 'economic_calendar_cache.json')
        
        # 1. Immediately load any existing cache so we have events ready
        self._load_cache()
        
        # 2. Try to refresh from the network (retains cache if rate-limited)
        self._refresh()

    # ── Public API ─────────────────────────────────────────────────────────────
    def is_blackout_now(self, symbol: str = "BTCUSD") -> tuple[bool, Optional[str]]:
        """
        Returns (is_blocked: bool, reason: str | None).

        Example:
            blocked, reason = guard.is_blackout_now("BTCUSD")
            if blocked:
                logger.warning(f"Trade blocked: {reason}")
        """
        self._maybe_refresh()
        now_utc = datetime.now(timezone.utc)

        for event in self._events:
            event_time = event.get("_dt")
            if event_time is None:
                continue

            delta_before = event_time - now_utc   # positive = event is in future
            delta_after  = now_utc - event_time   # positive = event is in past

            in_pre_window  = timedelta(0) <= delta_before <= timedelta(minutes=BLACKOUT_MINUTES_BEFORE)
            in_post_window = timedelta(0) <= delta_after  <= timedelta(minutes=BLACKOUT_MINUTES_AFTER)

            if in_pre_window or in_post_window:
                title   = event.get("title", "Unknown Event")
                country = event.get("country", "")
                impact  = event.get("impact", "")
                window  = "BEFORE" if in_pre_window else "AFTER"
                mins    = int(delta_before.total_seconds() / 60) if in_pre_window \
                          else int(delta_after.total_seconds() / 60)
                reason  = (
                    f"📰 NEWS BLACKOUT [{symbol}] — {impact.upper()} impact event "
                    f"'{title}' ({country}) is {mins} min {window} | "
                    f"Event UTC: {event_time.strftime('%Y-%m-%d %H:%M')}"
                )
                return True, reason

        return False, None

    def upcoming_events(self, hours_ahead: int = 24) -> list:
        """Return a list of upcoming HIGH-impact events within the next N hours."""
        self._maybe_refresh()
        now_utc = datetime.now(timezone.utc)
        cutoff  = now_utc + timedelta(hours=hours_ahead)
        return [
            e for e in self._events
            if e.get("_dt") and now_utc <= e["_dt"] <= cutoff
        ]

    # ── Internal helpers ───────────────────────────────────────────────────────
    def _maybe_refresh(self):
        if time.time() - self._last_refresh > REFRESH_INTERVAL_SECONDS:
            self._refresh()

    def _load_cache(self):
        """Loads events from the persistent local JSON file if it exists."""
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    cached_raw = json.load(f)
                if cached_raw:
                    self._events = self._parse_and_filter(cached_raw)
                    logger.info(f"📂 Loaded {len(self._events)} HIGH-impact news events from persistent local cache.")
            except Exception as e:
                logger.warning(f"⚠️ Could not load economic calendar cache: {e}")

    def _save_cache(self, raw_events: list):
        """Saves raw events to the persistent local JSON file."""
        try:
            # Create a clean serializable copy by removing the parsed _dt datetime object
            clean_events = []
            for ev in raw_events:
                clean_ev = {k: v for k, v in ev.items() if k != '_dt'}
                clean_events.append(clean_ev)
                
            os.makedirs(self.cache_dir, exist_ok=True)
            with open(self.cache_file, 'w', encoding='utf-8') as f:
                json.dump(clean_events, f, indent=2)
            logger.info(f"💾 Saved {len(clean_events)} events to persistent local news cache.")
        except Exception as e:
            logger.warning(f"⚠️ Could not save economic calendar cache: {e}")

    def _refresh(self):
        logger.info("📅 Refreshing ForexFactory economic calendar...")
        raw_events = []

        # Standard Google Chrome on Windows user-agent to bypass strict rate-limiting
        browser_user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

        for url in FF_URLS:
            try:
                req = urllib.request.Request(
                    url,
                    headers={"User-Agent": browser_user_agent}
                )
                with urllib.request.urlopen(req, timeout=15) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    raw_events.extend(data)
                    logger.info(f"  ✅ Fetched {len(data)} events from {url}")
            except urllib.error.URLError as e:
                logger.warning(f"  ⚠️ Could not fetch {url}: {e}. Retaining cached events.")
            except Exception as e:
                logger.warning(f"  ⚠️ Unexpected error fetching {url}: {e}")

        if raw_events:
            self._events = self._parse_and_filter(raw_events)
            self._last_refresh = time.time()
            self._save_cache(raw_events)
            logger.info(
                f"📅 Calendar loaded: {len(self._events)} HIGH-impact events "
                f"(next event: {self._next_event_str()})"
            )
        else:
            if self._events:
                logger.info(f"📅 Retaining {len(self._events)} events from active local cache.")
            else:
                logger.warning("📅 No calendar data retrieved and no cache found — blackout guard will pass all trades until next refresh.")

    def _parse_and_filter(self, raw: list) -> list:
        """Parse event datetimes and keep only HIGH-impact, relevant-country events."""
        filtered = []
        for ev in raw:
            # ── Impact filter — keep only HIGH ──────────────────────────────
            impact = ev.get("impact", "").strip()
            if impact.lower() != "high":
                continue

            # ── Country filter (ForexFactory uses 'country' not 'currency') ──
            country = ev.get("country", "").strip().upper()
            if country not in RELEVANT_COUNTRIES:
                continue

            # ── Parse datetime ───────────────────────────────────────────────
            date_str = ev.get("date", "")    # e.g. "2025-05-30T13:30:00-04:00"
            try:
                if date_str:
                    dt = datetime.fromisoformat(date_str)
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                    else:
                        dt = dt.astimezone(timezone.utc)
                    ev["_dt"] = dt
                else:
                    ev["_dt"] = None
            except ValueError:
                ev["_dt"] = None

            ev["country"] = country
            ev["impact"]  = impact
            filtered.append(ev)

        # Sort chronologically
        filtered.sort(key=lambda e: e.get("_dt") or datetime.max.replace(tzinfo=timezone.utc))
        return filtered

    def _next_event_str(self) -> str:
        now_utc = datetime.now(timezone.utc)
        upcoming = [e for e in self._events if e.get("_dt") and e["_dt"] > now_utc]
        if not upcoming:
            return "none this week"
        nxt = upcoming[0]
        return f"{nxt['title']} ({nxt['country']}) @ {nxt['_dt'].strftime('%Y-%m-%d %H:%M UTC')}"


# ── Singleton instance shared across the whole process ─────────────────────────
_guard_instance: Optional[NewsBlackoutGuard] = None


def get_news_guard() -> NewsBlackoutGuard:
    """Return the shared singleton NewsBlackoutGuard (lazy-init)."""
    global _guard_instance
    if _guard_instance is None:
        _guard_instance = NewsBlackoutGuard()
    return _guard_instance


if __name__ == "__main__":
    # Fix Windows console encoding so emoji in log messages don't crash
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
    guard = NewsBlackoutGuard()

    print("\n=== Upcoming HIGH-Impact Events (next 48h) ===")
    events = guard.upcoming_events(hours_ahead=48)
    if events:
        for e in events:
            print(f"  [{e['country']}] {e['title']:50s} @ {e['_dt'].strftime('%Y-%m-%d %H:%M UTC')}")
    else:
        print("  None in next 48 hours — safe window.")

    print("\n=== Blackout Status RIGHT NOW ===")
    for sym in ["BTCUSD", "XAUUSD"]:
        blocked, reason = guard.is_blackout_now(sym)
        status = f"[BLOCKED] {reason}" if blocked else "[CLEAR] Safe to trade"
        print(f"  {sym}: {status}")

    print("\n=== All Tracked HIGH-Impact Events This Week ===")
    for e in guard._events:
        dt_str = e['_dt'].strftime('%a %Y-%m-%d %H:%M UTC') if e.get('_dt') else 'time unknown'
        print(f"  [{e['country']}] {e['title']:50s} | {dt_str}")
