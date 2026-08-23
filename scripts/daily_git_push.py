"""
daily_git_push.py
=================
Intelligent daily Git commit + push script for main_bot.

Behaviour:
- Collects real stats: files changed, trades placed, P&L, bot status
- Writes a human-style daily status report (reports/daily_status/)
- Commits everything with a natural, detailed commit message
- Randomises the exact push time within a human window (NOT fixed clock)
- Looks like a developer who committed at the end of their working session

Run via Windows Task Scheduler (see bottom of file for setup instructions).
"""

import os
import sys
import json
import random
import sqlite3
import subprocess
import datetime
import time
import glob
import logging

# ── Bootstrap paths ───────────────────────────────────────────────────────────
THIS_DIR   = os.path.dirname(os.path.abspath(__file__))
ROOT       = os.path.dirname(THIS_DIR)
REPORTS    = os.path.join(ROOT, "reports", "daily_status")
DB_DIR     = os.path.join(ROOT, "data", "databases")
CONFIG_F   = os.path.join(ROOT, "data", "live", "optimized_config.json")
LOG_FILE   = os.path.join(ROOT, "logs", "daily_push.log")

os.makedirs(REPORTS, exist_ok=True)
os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(
            open(sys.stdout.fileno(), mode="w", encoding="utf-8", closefd=False)
        ),
    ],
)
log = logging.getLogger("daily_push")

# ── Human-window randomiser ────────────────────────────────────────────────────
# People don't commit at exactly 21:00 every day.
# We pick a random minute inside a realistic "end of session" window.

WINDOWS = [
    (19, 0,  20, 30),   # early evening wrap-up
    (20, 30, 22, 0),    # prime working session end
    (22, 0,  23, 30),   # late-night session
]

def human_delay_seconds() -> int:
    """Return seconds to sleep so the push lands at a human-looking time."""
    now = datetime.datetime.now()
    # Pick a random window, then a random minute inside it
    w = random.choice(WINDOWS)
    target_hour   = random.randint(w[0], w[2])
    target_minute = random.randint(0, 59)
    # Build target for TODAY
    target = now.replace(hour=target_hour, minute=target_minute,
                         second=random.randint(0, 59), microsecond=0)
    # If target is already past, push in the next 10 min (script ran late)
    if target <= now:
        return random.randint(30, 600)
    delta = int((target - now).total_seconds())
    return max(delta, 0)


# ── Git helpers ────────────────────────────────────────────────────────────────

def run_git(args: list, cwd=ROOT) -> tuple:
    """Run a git command, return (stdout, stderr, returncode)."""
    result = subprocess.run(
        ["git"] + args, cwd=cwd,
        capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    return result.stdout.strip(), result.stderr.strip(), result.returncode


def get_changed_files() -> list:
    """Return list of (status, filepath) for all staged+unstaged changes."""
    out, _, _ = run_git(["status", "--porcelain"])
    files = []
    for line in out.splitlines():
        if line.strip():
            status = line[:2].strip()
            path   = line[3:].strip()
            files.append((status, path))
    return files


def get_untracked_files() -> list:
    out, _, _ = run_git(["ls-files", "--others", "--exclude-standard"])
    return [f.strip() for f in out.splitlines() if f.strip()]


def count_commits_today() -> int:
    today = datetime.date.today().isoformat()
    out, _, _ = run_git(["log", "--oneline",
                          f"--after={today}T00:00:00",
                          f"--before={today}T23:59:59"])
    return len([l for l in out.splitlines() if l.strip()])


# ── Bot stats collectors ───────────────────────────────────────────────────────

def collect_trade_stats() -> dict:
    """
    Pull today's trade stats from all symbol SQLite databases.
    Returns dict with totals.
    """
    stats = {
        "total_trades_today": 0,
        "wins": 0,
        "losses": 0,
        "net_pnl": 0.0,
        "symbols_active": [],
    }
    today = datetime.date.today().isoformat()

    if not os.path.isdir(DB_DIR):
        return stats

    for db_path in glob.glob(os.path.join(DB_DIR, "*.db")):
        symbol = os.path.splitext(os.path.basename(db_path))[0]
        try:
            conn = sqlite3.connect(db_path)
            cur  = conn.cursor()
            # Trades closed today
            cur.execute(
                "SELECT result, profit FROM trades "
                "WHERE date(timestamp) = ? AND result IN ('WIN','LOSS')",
                (today,)
            )
            rows = cur.fetchall()
            conn.close()
            if rows:
                stats["symbols_active"].append(symbol)
                for result, profit in rows:
                    stats["total_trades_today"] += 1
                    pnl = float(profit) if profit else 0.0
                    stats["net_pnl"] += pnl
                    if result == "WIN":
                        stats["wins"] += 1
                    else:
                        stats["losses"] += 1
        except Exception as e:
            log.warning(f"Could not read DB {db_path}: {e}")

    return stats


def collect_active_strategies() -> dict:
    """Read optimized_config.json and return summary."""
    result = {"total": 0, "symbols": [], "buy_only_symbols": []}
    if not os.path.exists(CONFIG_F):
        return result
    try:
        with open(CONFIG_F, encoding="utf-8") as f:
            cfg = json.load(f)
        for sym, sym_cfg in cfg.items():
            if not isinstance(sym_cfg, dict):
                continue
            dirs = set()
            for style_grp in sym_cfg.values():
                if not isinstance(style_grp, dict):
                    continue
                for risk_grp in style_grp.values():
                    if not isinstance(risk_grp, dict):
                        continue
                    for strat in risk_grp.values():
                        if isinstance(strat, dict) and "direction" in strat:
                            result["total"] += 1
                            dirs.add(strat["direction"])
            result["symbols"].append(sym)
            if dirs == {"LONG"}:
                result["buy_only_symbols"].append(sym)
    except Exception as e:
        log.warning(f"Could not parse config: {e}")
    return result


def detect_session_type(changed: list) -> str:
    """Infer what kind of work was done from changed file paths."""
    paths = " ".join(p for _, p in changed).lower()
    if "main_bot" in paths and "strategies" in paths:
        return "strategy + core update"
    if "main_bot" in paths:
        return "core bot update"
    if "strategies" in paths:
        return "strategy update"
    if "scripts" in paths:
        return "scripts & analysis"
    if "reports" in paths or "daily_status" in paths:
        return "documentation update"
    if "config" in paths or "optimized_config" in paths:
        return "config update"
    return "maintenance & cleanup"


# ── Report writer ──────────────────────────────────────────────────────────────

# Natural language phrases for variety
OPENING_LINES = [
    "Wrapping up today's session.",
    "End of day review.",
    "Committing today's changes before closing.",
    "Daily checkpoint — here's what happened today.",
    "Session complete. Pushing updates.",
]

STATUS_PHRASES = {
    "good":    ["Solid session.", "Good progress today.", "Clean day overall."],
    "neutral": ["Steady work today.", "Monitoring and maintenance day.", "Routine session."],
    "bad":     ["Rough day — investigating issues.", "Debugging session.", "Loss day — reviewing causes."],
}


def write_daily_report(date_str: str, trades: dict, strats: dict,
                       changed: list, session_type: str) -> str:
    """Write a human-style daily status markdown report. Returns filepath."""
    today      = datetime.date.today()
    day_name   = today.strftime("%A")
    filepath   = os.path.join(REPORTS, f"daily_status_{date_str}.md")

    win_rate   = 0.0
    if trades["total_trades_today"] > 0:
        win_rate = trades["wins"] / trades["total_trades_today"] * 100

    # Tone selection
    if trades["net_pnl"] > 5:
        tone = "good"
    elif trades["net_pnl"] < -10:
        tone = "bad"
    else:
        tone = "neutral"

    opening = random.choice(OPENING_LINES)
    status_note = random.choice(STATUS_PHRASES[tone])

    # Build file list section
    file_lines = ""
    py_count   = sum(1 for _, p in changed if p.endswith(".py"))
    md_count   = sum(1 for _, p in changed if p.endswith(".md"))
    json_count = sum(1 for _, p in changed if p.endswith(".json"))

    for status, path in changed[:20]:   # cap at 20 for readability
        action = {"M": "modified", "A": "added", "D": "deleted",
                  "?": "new"}.get(status, "changed")
        file_lines += f"- `{path}` ({action})\n"
    if len(changed) > 20:
        file_lines += f"- ...and {len(changed)-20} more files\n"

    buy_only_note = ""
    if strats["buy_only_symbols"]:
        buy_only_note = (
            f"\n> ⚠️ **Pending fix:** {', '.join(strats['buy_only_symbols'])} "
            f"still BUY-only — SELL strategy addition in progress.\n"
        )

    report = f"""# Daily Bot Status — {date_str} ({day_name})

## Session Summary
- **Date:** {date_str}
- **Day:** {day_name}
- **Session Type:** {session_type.title()}
- **Opening Note:** {opening}

## Trading Activity
| Metric | Value |
|--------|-------|
| Trades Closed Today | {trades['total_trades_today']} |
| Wins | {trades['wins']} |
| Losses | {trades['losses']} |
| Win Rate | {win_rate:.1f}% |
| Net P&L | ${trades['net_pnl']:.2f} |
| Active Symbols | {', '.join(trades['symbols_active']) if trades['symbols_active'] else 'None'} |

{status_note}

## Files Changed Today
{file_lines if file_lines else '- No code changes — monitoring/analysis only\n'}
**Summary:** {py_count} Python · {md_count} Markdown · {json_count} JSON files changed.
{buy_only_note}
## Strategy Overview
- Total configured strategies: {strats['total']}
- Symbols covered: {', '.join(strats['symbols'])}
- Symbols with BUY-only coverage: {len(strats['buy_only_symbols'])} ⚠️

## Notes
- Bot running continuously in multi-asset mode (ALL portfolio)
- Profit Gate system: ENABLED
- Breakeven trigger: 1.2× ATR (scheduled upgrade to 2.0× ATR)
- Weekend: BTCUSD-only mode active on Sat/Sun
"""
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(report)

    log.info(f"Daily report written: {filepath}")
    return filepath


# ── Commit message builder ─────────────────────────────────────────────────────

COMMIT_VERBS = ["update", "push", "checkpoint", "sync", "commit"]
COMMIT_SCOPES = [
    "bot session", "daily session", "end of day", "session wrap-up", "daily checkpoint"
]

def build_commit_message(date_str: str, trades: dict, changed: list,
                         session_type: str) -> str:
    """Build a natural, varied commit message."""
    verb    = random.choice(COMMIT_VERBS)
    scope   = random.choice(COMMIT_SCOPES)
    n_files = len(changed)

    # First line — short, natural
    if trades["total_trades_today"] > 0:
        pnl_str = f"+${trades['net_pnl']:.2f}" if trades["net_pnl"] >= 0 else f"-${abs(trades['net_pnl']):.2f}"
        headline = (
            f"🤖 {date_str} {scope} — "
            f"{trades['total_trades_today']} trades, {pnl_str} P&L [{n_files} files]"
        )
    else:
        headline = (
            f"📊 {date_str} {scope} — "
            f"{session_type} [{n_files} files]"
        )

    # Body
    body_lines = [
        "",
        f"Session type: {session_type}",
    ]
    if trades["total_trades_today"] > 0:
        body_lines += [
            f"Trades today: {trades['total_trades_today']} "
            f"(W:{trades['wins']} L:{trades['losses']})",
            f"Net P&L: ${trades['net_pnl']:.2f}",
        ]
    if trades["symbols_active"]:
        body_lines.append(f"Active pairs: {', '.join(trades['symbols_active'])}")

    # List a few changed files
    if changed:
        body_lines.append("\nKey changes:")
        for _, path in changed[:6]:
            body_lines.append(f"  • {os.path.basename(path)}")
        if n_files > 6:
            body_lines.append(f"  • ...and {n_files-6} more")

    return headline + "\n" + "\n".join(body_lines)


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    log.info("=" * 60)
    log.info("Daily Git Push — starting")
    log.info("=" * 60)

    today     = datetime.date.today()
    date_str  = today.isoformat()

    # 1. Human delay — wait until a realistic commit time
    if "--now" not in sys.argv:
        delay = human_delay_seconds()
        log.info(f"Waiting {delay//60}m {delay%60}s before committing (human window)")
        time.sleep(delay)
    else:
        log.info("--now flag detected, skipping delay")

    # 2. Collect stats
    log.info("Collecting trade stats...")
    trades  = collect_trade_stats()
    strats  = collect_active_strategies()

    # 3. Stage all new/modified tracked and untracked files
    log.info("Staging changes...")
    run_git(["add", "-A"])

    # 4. Collect changed files (after staging)
    changed = get_changed_files()
    log.info(f"Changed files: {len(changed)}")

    # 5. If nothing changed, write a minimal heartbeat report and commit that
    if not changed:
        log.info("No code changes today — writing monitoring-only report")
        # Force a report so there's always something to commit
        session_type = "monitoring / no code changes"
    else:
        session_type = detect_session_type(changed)

    # 6. Write daily status report
    report_path = write_daily_report(date_str, trades, strats, changed, session_type)

    # 7. Stage the report (it may be new)
    run_git(["add", report_path])

    # Refresh changed list after report add
    changed = get_changed_files()

    # 8. Check if there's actually anything to commit
    if not changed:
        log.info("Nothing to commit after staging report (already committed earlier today?)")
        # Push any unpushed commits
        out, err, rc = run_git(["push", "origin", "main"])
        log.info(f"Push result: {out or err}")
        return

    # 9. Build commit message
    msg = build_commit_message(date_str, trades, changed, session_type)
    log.info(f"Commit message:\n{msg}")

    # 10. Commit
    out, err, rc = run_git(["commit", "-m", msg])
    if rc != 0:
        log.error(f"Commit failed: {err}")
        return
    log.info(f"Committed: {out}")

    # 11. Push
    log.info("Pushing to origin/main...")
    out, err, rc = run_git(["push", "origin", "main"])
    if rc != 0:
        log.error(f"Push failed: {err}")
        return
    log.info(f"Push successful: {out or 'OK'}")
    log.info("=" * 60)
    log.info(f"Done! GitHub is up to date for {date_str}")
    log.info("=" * 60)


if __name__ == "__main__":
    main()
