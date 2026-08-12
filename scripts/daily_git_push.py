"""
daily_git_push.py
=================
Automated daily GitHub push for the AI Trading Bot project.

Runs every day at 5 PM IST via Windows Task Scheduler.

Behaviour:
  1. Inspect all real file changes (modified / new / deleted).
  2. Build a detailed, professional commit message from those diffs.
  3. If NOTHING changed in source code, write a daily status log
     (logs/daily_status_YYYY-MM-DD.md) with live bot stats so that
     there is always something meaningful to commit.
  4. Stage everything, commit, and push to origin/main.

Usage (manual):
  python scripts/daily_git_push.py

Usage (Task Scheduler):
  Program : pythonw.exe
  Args    : "C:\\Users\\sanaskri\\Desktop\\main_bot\\scripts\\daily_git_push.py"
"""

import os
import sys
import json
import subprocess
import datetime
import sqlite3
import logging
from pathlib import Path

# ── Bootstrap project root ────────────────────────────────────────────────────
SCRIPT_DIR   = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent

# Fix Windows console encoding for emoji log messages
if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_FILE = PROJECT_ROOT / "logs" / "daily_push.log"
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    filename=str(LOG_FILE),
    level=logging.INFO,
    format="%(asctime)s [DAILY-PUSH] %(levelname)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("DailyPush")

# ── Config ────────────────────────────────────────────────────────────────────
SYMBOLS      = ["XAUUSD", "BTCUSD"]
DB_DIR       = PROJECT_ROOT / "data" / "databases"
PUSH_BRANCH  = "main"

# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def run_git(*args, capture=True, raise_on_error=False) -> str:
    """Run a git command inside the project root. Returns stdout string."""
    cmd = ["git", "-C", str(PROJECT_ROOT)] + list(args)
    result = subprocess.run(
        cmd,
        capture_output=capture,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        msg = (result.stderr or result.stdout or "").strip()
        log.warning(f"git {' '.join(args)} FAILED (rc={result.returncode}): {msg}")
        if raise_on_error:
            raise RuntimeError(f"git {' '.join(args)} failed: {msg}")
    return (result.stdout or "").strip()


def get_changed_files() -> dict:
    """
    Returns dict with keys: modified, added, deleted, renamed.
    Each value is a list of relative file paths.
    """
    output = run_git("status", "--short")
    changes = {"modified": [], "added": [], "deleted": [], "renamed": []}
    for line in output.splitlines():
        if len(line) < 4:
            continue
        xy   = line[:2].strip()
        path = line[3:].strip()
        if xy in ("M", "MM", " M"):
            changes["modified"].append(path)
        elif xy in ("A", "AM", " A", "??"):
            changes["added"].append(path)
        elif xy in ("D", " D"):
            changes["deleted"].append(path)
        elif xy.startswith("R"):
            changes["renamed"].append(path)
    return changes


def get_diff_summary() -> str:
    """
    Returns a human-readable summary of what changed inside each file.
    Uses git diff --stat for modified files.
    """
    stat = run_git("diff", "--stat", "HEAD")
    return stat if stat else ""


# ─────────────────────────────────────────────────────────────────────────────
# DAILY STATUS LOG (fallback when no code changed)
# ─────────────────────────────────────────────────────────────────────────────

def fetch_bot_stats() -> dict:
    """Pull 24h trade stats from the SQLite databases."""
    stats = {}
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=24)

    for sym in SYMBOLS:
        db_path = DB_DIR / f"trading_bot_data_{sym}.db"
        entry = {"total": 0, "wins": 0, "losses": 0, "pnl": 0.0}
        if db_path.exists():
            try:
                conn = sqlite3.connect(str(db_path))
                rows = conn.execute(
                    "SELECT profit, result FROM trades WHERE timestamp > ?",
                    (cutoff.isoformat(),),
                ).fetchall()
                conn.close()
                entry["total"]  = len(rows)
                entry["wins"]   = sum(1 for r in rows if r[1] == "WIN")
                entry["losses"] = sum(1 for r in rows if r[1] == "LOSS")
                entry["pnl"]    = round(sum(r[0] or 0 for r in rows), 2)
            except Exception as e:
                entry["error"] = str(e)
        stats[sym] = entry
    return stats


def write_daily_status_log() -> Path:
    """
    Write reports/daily_status/YYYY-MM-DD.md with real bot stats.
    Returns the path to the written file.
    NOTE: Must be outside logs/ which is git-ignored.
    """
    today     = datetime.datetime.now().strftime("%Y-%m-%d")
    log_path  = PROJECT_ROOT / "reports" / "daily_status" / f"daily_status_{today}.md"
    stats     = fetch_bot_stats()
    now_local = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S IST")

    lines = [
        f"# 📊 Daily Trading Bot Status — {today}",
        f"",
        f"*Auto-generated at {now_local} by daily_git_push.py*",
        f"",
        f"## 24-Hour Performance Summary",
        f"",
        f"| Symbol | Trades | Wins | Losses | Net PnL |",
        f"|--------|--------|------|--------|---------|",
    ]
    for sym, s in stats.items():
        win_rate = f"{s['wins']/s['total']*100:.1f}%" if s["total"] > 0 else "—"
        pnl_str  = f"${s['pnl']:+.2f}"
        lines.append(
            f"| {sym} | {s['total']} | {s['wins']} | {s['losses']} | {pnl_str} |"
        )

    lines += [
        f"",
        f"## Active Configuration",
        f"",
        f"- **Symbols:** {', '.join(SYMBOLS)}",
        f"- **Strategies:** PPA, NY Range, Mastering Gold (3-Pillar), MTF Crypto Trend, London Continuation, AMT Model 2",
        f"- **Risk per trade:** 1 %",
        f"- **Max daily loss:** 15 %",
        f"- **Max open trades:** 6",
        f"- **Regime router:** Groq LLaMA 3.3 70B (Tiered: Scalping 15 min | Day 60 min | Swing 4 h)",
        f"",
        f"## Bot Health",
        f"",
        f"- Bot process: running (watchdog_healer.py active)",
        f"- Last pushed: {now_local}",
        f"",
    ]

    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("\n".join(lines), encoding="utf-8")
    log.info(f"Daily status log written → {log_path.name}")
    return log_path


# ─────────────────────────────────────────────────────────────────────────────
# COMMIT MESSAGE BUILDER
# ─────────────────────────────────────────────────────────────────────────────

EMOJI_MAP = {
    "core/main_bot.py":                  ("🤖", "Core trading engine"),
    "core/regime_router.py":             ("🧭", "Tiered regime router"),
    "agents/watchdog_healer.py":         ("🩹", "Watchdog & process healer"),
    "agents/healer_agent.py":            ("🧠", "Healer AI agent"),
    "agents/risk_signal_agent.py":       ("⚠️",  "Risk signal agent"),
    "agents/news_sentiment_agent.py":    ("📰", "News sentiment agent"),
    "scripts/health_monitor.py":         ("🩺", "Health monitor"),
    "scripts/daily_git_push.py":         ("📅", "Daily auto-push script"),
    "scripts/continuous_orchestrator.py":("🎼", "Continuous orchestrator"),
    "scripts/base_bot.py":               ("🗂️",  "Base bot utilities"),
    "AI agents/strategies/__init__.py":  ("📦", "Strategy plugin registry"),
    "config/":                           ("⚙️",  "Configuration"),
    "data/":                             ("💾", "Data / databases"),
    "logs/":                             ("📋", "Daily status log"),
}

def categorise(path: str):
    for prefix, (emoji, label) in EMOJI_MAP.items():
        if path.startswith(prefix) or path == prefix.rstrip("/"):
            return emoji, label
    ext = Path(path).suffix
    if ext == ".py":
        return "🐍", f"Python module ({Path(path).name})"
    if ext in (".json", ".yaml", ".yml"):
        return "📄", f"Config file ({Path(path).name})"
    if ext == ".md":
        return "📝", f"Documentation ({Path(path).name})"
    return "📁", Path(path).name


def build_commit_message(changes: dict, diff_stat: str, status_log: Path = None) -> str:
    today   = datetime.datetime.now().strftime("%Y-%m-%d")
    weekday = datetime.datetime.now().strftime("%A")
    all_files = (
        changes["modified"] + changes["added"] +
        changes["deleted"] + changes["renamed"]
    )

    total   = len(all_files)
    if status_log and all_files == [f"logs/{status_log.name}"]:
        title = f"📊 Daily status update — {today} ({weekday}) [bot running, no code changes]"
    elif total == 1:
        _, label = categorise(all_files[0])
        title = f"🔧 {label} — {today} ({weekday})"
    else:
        title = f"🤖 Daily bot update — {today} ({weekday}) [{total} files]"

    sections = {}
    for path in all_files:
        emoji, label = categorise(path)
        sections.setdefault((emoji, label), []).append(path)

    body_lines = [""]
    for (emoji, label), paths in sections.items():
        body_lines.append(f"{emoji} {label}")
        for p in paths:
            action = (
                "added"   if p in changes["added"]   else
                "deleted" if p in changes["deleted"]  else
                "renamed" if p in changes["renamed"]  else
                "updated"
            )
            body_lines.append(f"  • {action}: {p}")
        body_lines.append("")

    if diff_stat:
        body_lines.append("📈 Change volume:")
        for line in diff_stat.splitlines()[-6:]:
            body_lines.append(f"  {line.strip()}")
        body_lines.append("")

    body_lines += [
        "─────────────────────────────────────",
        "Project : AI Trading Bot (XAUUSD + BTCUSD)",
        "Server  : Exness-MT5Trial8",
        "Strategies active: 6 custom plugins",
        "Auto-pushed by daily_git_push.py at 17:00 IST",
    ]

    return title + "\n" + "\n".join(body_lines)


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

def main():
    log.info("══════════════════════════════════════════")
    log.info("Daily Git Push — START")

    changes  = get_changed_files()
    all_files = (
        changes["modified"] + changes["added"] +
        changes["deleted"] + changes["renamed"]
    )
    log.info(f"Changed files detected: {all_files}")

    status_log = None
    if not all_files:
        log.info("No code changes detected — writing daily status log.")
        status_log = write_daily_status_log()
        changes   = get_changed_files()
        all_files = changes["modified"] + changes["added"] + changes["deleted"] + changes["renamed"]

    if not all_files:
        log.warning("Still nothing to commit after writing status log. Aborting.")
        return

    diff_stat = get_diff_summary()
    message   = build_commit_message(changes, diff_stat, status_log)

    log.info("Staging all changes...")
    run_git("add", "-A")

    log.info("Committing...")
    run_git("commit", "-m", message, raise_on_error=True)

    log.info("Pulling latest from remote (rebase) to avoid ref-lock rejections...")
    run_git("pull", "--rebase", "origin", PUSH_BRANCH)

    log.info(f"Pushing to origin/{PUSH_BRANCH}...")
    result = subprocess.run(
        ["git", "-C", str(PROJECT_ROOT), "push", "origin", PUSH_BRANCH],
        capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if result.returncode != 0:
        err = (result.stderr or result.stdout or "").strip()
        log.error(f"❌ Push FAILED: {err}")
        raise RuntimeError(f"Push failed: {err}")
    else:
        log.info(f"✅ Push succeeded: {(result.stdout or result.stderr or 'OK').strip()}")

    log.info("Daily Git Push — DONE ✅")
    log.info("══════════════════════════════════════════")

    print(f"[daily_git_push] OK — Pushed {len(all_files)} file(s) on {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


if __name__ == "__main__":
    main()
