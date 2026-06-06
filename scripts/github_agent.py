"""
github_agent.py
===============
Smart GitHub Developer Agent for AI Trading Bot Project. (Status: Now Positive / Active)
Acts like an experienced developer — reviews changes,
writes meaningful commits, comments on findings,
handles push/pull, releases, rollbacks, and auto-tagging.

Usage:
    python scripts/github_agent.py              # Auto-detect and push to dev branch (default)
    python scripts/github_agent.py --yes        # Push to dev branch immediately (unattended)
    python scripts/github_agent.py --branch main # Push to specific branch (e.g., main)
    python scripts/github_agent.py --release    # Merge dev branch -> main, auto-tag, and push
    python scripts/github_agent.py --rollback   # Revert the last commit and push the revert
    python scripts/github_agent.py --pull       # Pull latest from GitHub
    python scripts/github_agent.py --review     # Review changes without pushing (dry-run)
    python scripts/github_agent.py --status     # Show what changed and last commits
"""

import os
import sys
import subprocess
import json
import re
from datetime import datetime
from pathlib import Path

# Bootstrap path to allow absolute imports
ROOT = Path(__file__).parent.parent.resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

LOG_FILE = ROOT / "logs" / "github_agent.log"

# Files the agent never touches
NEVER_COMMIT = [
    ".env",
    "*.env",
    "*.db",
    "*.sqlite",
    "*.pkl",
    "*.csv",
    "*.log",
    "*.bak",
    "__pycache__",
    "venv/",
    "data/historical/",
    "data/live/",
    "data/databases/",
    "logs/",
    "account/",
    "reports/daily/",
    "scratch/",
]

# Folders to map to commit scopes
CHANGE_CATEGORIES = {
    "core/":          "🔧 Bot Engine",
    "agents/":        "🤖 AI Agents",
    "strategies/":    "📈 Trading Strategies",
    "config/":        "⚙️ Configuration",
    "scripts/":       "🛠️ Scripts & Tools",
    "models/":        "🧠 ML Models",
    "reports/":       "📊 Reports",
    "logs/":          "📝 Logs & Backtests",
    ".gitignore":     "🔒 Security",
    "README.md":      "📖 Documentation",
    "requirements.txt": "📦 Dependencies",
}


def git(cmd):
    """Run a git command, return (stdout, returncode)"""
    result = subprocess.run(
        f"git {cmd}",
        cwd=ROOT,
        shell=True,
        capture_output=True,
        text=True
    )
    return result.stdout.strip(), result.returncode


def log(msg):
    """Write to log file and print"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {msg}"
    print(line)
    LOG_FILE.parent.mkdir(exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def get_current_branch():
    """Get the active branch name."""
    branch, _ = git("branch --show-current")
    return branch if branch else "dev"


def get_changed_files():
    """Get all changed files with their status, excluding blacklisted files."""
    output, _ = git("status --porcelain")
    if not output:
        return []

    changes = []
    for line in output.split("\n"):
        if not line.strip():
            continue
        status = line[:2].strip()
        filepath = line[3:].strip()

        # Check if the file is blacklisted
        skip = False
        for pattern in NEVER_COMMIT:
            clean_pat = pattern.replace("*", "")
            if clean_pat in filepath:
                skip = True
                break
        if skip:
            # If it is staged (status[0] is not space or '?'), automatically unstage it
            if len(line) > 0 and line[0] not in (" ", "?"):
                git(f'restore --staged "{filepath}"')
                log(f"⚠️ Unstaged blacklisted file: {filepath}")
            continue
        changes.append((status, filepath))

    return changes


def categorize_changes(changes):
    """Group changes by category directories."""
    grouped = {}
    uncategorized = []

    for status, filepath in changes:
        matched = False
        for prefix, category in CHANGE_CATEGORIES.items():
            if filepath.startswith(prefix) or filepath == prefix.rstrip("/"):
                if category not in grouped:
                    grouped[category] = []
                grouped[category].append((status, filepath))
                matched = True
                break
        if not matched:
            uncategorized.append((status, filepath))

    if uncategorized:
        grouped["📁 Other"] = uncategorized

    return grouped


def get_diff_summary(filepath):
    """Get lines added/removed and key changes inside a file diff."""
    diff, _ = git(f"diff HEAD -- {filepath}")
    if not diff:
        diff, _ = git(f"diff --cached -- {filepath}")

    if not diff:
        return "new file added"

    lines = diff.split("\n")
    added = len([l for l in lines if l.startswith("+") and not l.startswith("+++")])
    removed = len([l for l in lines if l.startswith("-") and not l.startswith("---")])

    findings = []
    if "def " in diff:
        new_funcs = re.findall(r'^\+.*def (\w+)', diff, re.MULTILINE)
        if new_funcs:
            findings.append(f"functions: {', '.join(new_funcs[:3])}")

    if "class " in diff:
        new_classes = re.findall(r'^\+.*class (\w+)', diff, re.MULTILINE)
        if new_classes:
            findings.append(f"classes: {', '.join(new_classes[:2])}")

    if "PATHS[" in diff:
        findings.append("paths updated")

    if "risk" in diff.lower() or "lot_size" in diff.lower():
        findings.append("risk params modified")

    if "strategy" in diff.lower():
        findings.append("strategy logic updated")

    summary = f"+{added} / -{removed} lines"
    if findings:
        summary += f" | {', '.join(findings)}"

    return summary


def detect_deployed_strategies(changes):
    """Scan staged changes for newly deployed or updated strategy files."""
    deployed = []
    for _, filepath in changes:
        # Match files like strategies/deployed/precision_price_action.py
        if filepath.startswith("strategies/deployed/") or filepath.startswith("strategies/"):
            path_obj = Path(filepath)
            if path_obj.suffix == ".py" and path_obj.name != "__init__.py":
                # Convert precision_price_action.py -> precision-price-action
                clean_name = path_obj.stem.replace("_", "-")
                deployed.append(clean_name)
    return deployed


def generate_commit_message(grouped_changes):
    """Generate conventional commit message title and detailed change descriptions."""
    now = datetime.now().strftime("%Y-%m-%d")
    categories = list(grouped_changes.keys())
    all_files = [f for files in grouped_changes.values() for _, f in files]
    total_files = len(all_files)

    # Resolve primary conventional type prefix
    if "🔧 Bot Engine" in categories:
        prefix = "refactor" if total_files > 3 else "fix"
    elif "🤖 AI Agents" in categories or "📈 Trading Strategies" in categories:
        prefix = "feat"
    elif "⚙️ Configuration" in categories:
        prefix = "config"
    elif "📖 Documentation" in categories:
        prefix = "docs"
    elif "🔒 Security" in categories:
        prefix = "security"
    else:
        prefix = "chore"

    primary_category = categories[0].split(" ", 1)[-1]

    if total_files == 1:
        _, filepath = list(grouped_changes.values())[0][0]
        filename = Path(filepath).name
        title = f"{prefix}: update {filename}"
    elif len(categories) == 1:
        title = f"{prefix}: update {primary_category.lower()} ({total_files} files)"
    else:
        title = f"{prefix}: update {primary_category.lower()} and {len(categories)-1} other area(s)"

    body_lines = [
        "",
        "## What changed",
    ]

    for category, files in grouped_changes.items():
        body_lines.append(f"\n**{category}** ({len(files)} file(s)):")
        for status, filepath in files:
            status_word = {
                "M": "modified",
                "A": "added",
                "D": "deleted",
                "R": "renamed",
                "?": "new",
            }.get(status, "changed")

            diff_summary = get_diff_summary(filepath)
            body_lines.append(f"  - `{filepath}` — {status_word} | {diff_summary}")

    body_lines += [
        "",
        "## Context",
        f"- Auto-committed by GitHub Agent on {now}",
        f"- Total: {total_files} file(s) changed across {len(categories)} area(s)",
        "- Excluded databases, environments, and raw data logs via .gitignore rules",
    ]

    return title, "\n".join(body_lines)


def print_developer_review(grouped_changes):
    """Print code review recommendations and structural checks."""
    print("\n" + "=" * 60)
    print("  📋 CODE REVIEW FINDINGS — GitHub Developer Agent")
    print("=" * 60)

    all_files = [f for files in grouped_changes.values() for _, f in files]
    print(f"\n🔍 Analyzing {len(all_files)} pending file changes:\n")

    for category, files in grouped_changes.items():
        print(f"  {category}")
        for status, filepath in files:
            icon = {"M": "✏️", "A": "➕", "D": "🗑️", "?": "🆕"}.get(status, "📄")
            diff_summary = get_diff_summary(filepath)
            print(f"    {icon} {filepath}")
            print(f"       └─ {diff_summary}")

    print("\n💡 DEVELOPER FEEDBACK:")
    all_paths = " ".join(all_files)

    if "strategies/" in all_paths:
        print("  → Strategy updates detected. Verify backtest profiles before deploying live.")
    if "core/main_bot.py" in all_paths:
        print("  → Core bot logic modified. Run a dry/sandbox run on Exness before full accounts.")
    if "config/" in all_paths:
        print("  → Configuration variables adjusted. Make sure no secret credentials got exposed.")
    if "requirements.txt" in all_paths:
        print("  → Dependencies changed. Run 'pip install -r requirements.txt' locally.")
    if len(all_files) > 10:
        print(f"  ⚠️  Large change set ({len(all_files)} files). Consider committing smaller logical modules.")
    print()


def pull_from_github(branch=None):
    """Sync latest commits from GitHub to prevent push conflicts."""
    if branch is None:
        branch = get_current_branch()
    log(f"Syncing branch: {branch}")
    output, code = git(f"pull origin {branch} --rebase")
    if code == 0:
        log("✅ Local repository is up to date with remote.")
        print(output)
        return True
    else:
        log(f"⚠️ Rebase pull failed: {output}. Retrying standard merge...")
        output2, code2 = git(f"pull origin {branch}")
        if code2 == 0:
            log("✅ Pull (standard merge) completed successfully.")
            return True
        else:
            log("❌ Pull failed. Conflict detected. Please resolve conflicts manually in VS Code.")
            return False


def rollback_last_commit():
    """Safely undoes the last commit and pushes the revert to the current branch."""
    branch = get_current_branch()
    log(f"🔴 Starting rollback workflow on branch: {branch}")

    # Check if there are uncommitted changes
    changes = get_changed_files()
    if changes:
        log("❌ Cannot rollback: You have uncommitted changes. Stash or commit them first.")
        return

    # Run git revert
    log("Running revert on last commit (HEAD)...")
    out, code = git("revert HEAD --no-edit")
    if code != 0:
        log(f"❌ Revert failed: {out}")
        return

    log("✅ Safe revert committed locally.")
    print(out)

    # Push to origin
    log(f"Pushing revert to remote: origin/{branch}...")
    push_out, push_code = git(f"push origin {branch}")
    if push_code == 0:
        log("✅ Rollback pushed to GitHub successfully.")
    else:
        log(f"❌ Rollback push failed: {push_out}")


def run_release_merge(source_branch="dev", target_branch="main"):
    """Handles the stable release merge: dev -> main, runs tagging, and pushes."""
    current = get_current_branch()
    log(f"🚀 Starting release merge: {source_branch} ➔ {target_branch}")

    # Verify no uncommitted changes
    if get_changed_files():
        log("❌ Cannot release: You have uncommitted changes. Clean your branch first.")
        return

    # Ensure we have the latest dev and main
    log("Fetching latest remote branches...")
    git("fetch origin")

    # Checkout target
    log(f"Switching to target branch: {target_branch}")
    out, code = git(f"checkout {target_branch}")
    if code != 0:
        log(f"❌ Switch branch failed: {out}")
        # Try to switch back
        git(f"checkout {current}")
        return

    # Pull latest target
    pull_from_github(target_branch)

    # Merge dev
    log(f"Merging {source_branch} into {target_branch}...")
    merge_out, merge_code = git(f"merge {source_branch} --no-ff -m \"release: merge {source_branch} into {target_branch}\"")
    if merge_code != 0:
        log(f"❌ Merge failed: {merge_out}. Please resolve conflicts manually.")
        return

    # Check if a strategy was recently deployed to tag it
    log("Scanning merge history for deployed strategies...")
    # Get files changed in the merge
    diff_files, _ = git("diff --name-only HEAD^")
    deployed_strategies = []
    for line in diff_files.splitlines():
        if line.startswith("strategies/deployed/") or line.startswith("strategies/"):
            path_obj = Path(line)
            if path_obj.suffix == ".py" and path_obj.name != "__init__.py":
                deployed_strategies.append(path_obj.stem.replace("_", "-"))

    # Tagging
    tag_created = False
    if deployed_strategies:
        for strat in deployed_strategies:
            tag_name = f"v1.0-{strat}"
            log(f"🏷️ Deployed strategy found. Creating release tag: {tag_name}")
            # Delete tag locally if it already exists to avoid collisions
            git(f"tag -d {tag_name}")
            tag_out, tag_code = git(f"tag -a {tag_name} -m \"Strategy deploy release: {strat}\"")
            if tag_code == 0:
                tag_created = True
            else:
                log(f"⚠️ Tagging failed: {tag_out}")

    # Push main branch
    log(f"Pushing release merge to origin/{target_branch}...")
    push_out, push_code = git(f"push origin {target_branch}")

    if push_code == 0:
        log("✅ Release merged and pushed to main successfully.")
        if tag_created:
            log("Pushing version tags to remote...")
            git("push origin --tags")
    else:
        log(f"❌ Release push failed: {push_out}")

    # Switch back to original branch
    log(f"Returning to branch: {current}")
    git(f"checkout {current}")


def push_to_github(branch=None, dry_run=False, yes_mode=False):
    """Stages files, reviews modifications, generates commits, and pushes to remote branch."""
    if branch is None:
        branch = get_current_branch()
    changes = get_changed_files()
    if not changes:
        print("\n✅ Working tree is clean. GitHub is already up to date.")
        return

    grouped = categorize_changes(changes)

    # Show code review findings
    print_developer_review(grouped)

    # Generate conventional commit details
    title, body = generate_commit_message(grouped)
    print(f"📝 PROPOSED COMMIT:")
    print(f"   Title: {title}")
    print(f"   Body:  {len(body.splitlines())} lines of descriptions\n")

    if dry_run:
        print("🔍 Dry-run mode active. No commits or remote pushes executed.")
        return

    # Check for confirmation
    if not yes_mode:
        confirm = input("Push changes to GitHub? (y/n/edit): ").strip().lower()
        if confirm == "n":
            print("Action cancelled by user.")
            return
        elif confirm == "edit":
            title = input("Enter custom commit title: ").strip()
            if not title:
                print("Invalid title. Action cancelled.")
                return

    # Stage files
    for _, filepath in changes:
        git(f'add "{filepath}"')
    log(f"Staged {len(changes)} changed files.")

    # Write commit description to temp file to support multiline string
    full_message = f"{title}\n{body}"
    msg_file = ROOT / "logs" / ".commit_msg_temp"
    msg_file.parent.mkdir(exist_ok=True)
    msg_file.write_text(full_message, encoding="utf-8")

    _, commit_code = git(f'commit -F "{msg_file}"')
    msg_file.unlink(missing_ok=True)

    if commit_code != 0:
        log("❌ Commit action failed.")
        return

    # Pull & Push
    if not pull_from_github(branch):
        log("❌ Aborting push because pull/sync failed. Please resolve conflicts first.")
        return
    log(f"Pushing updates to remote branch: {branch}...")
    push_out, push_code = git(f"push origin {branch}")

    if push_code == 0:
        log("✅ Successfully pushed updates to GitHub!")
        print(f"\n🚀 Pushed successfully to origin/{branch}!")
    else:
        log(f"❌ Push failed: {push_out}")


def show_status():
    """Display overall repository branch and last commits."""
    print("\n" + "=" * 50)
    print("  📊 GIT REPOSITORY STATUS")
    print("=" * 50)
    out, _ = git("status")
    print(out)

    print("\n📜 LAST 5 COMMITS:")
    log_out, _ = git("log --oneline -5")
    print(log_out)

    print("\n🌐 CONFIGURED REMOTE:")
    rem, _ = git("remote -v")
    print(rem if rem else "No remote repo connected.")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Smart GitHub Developer Agent CLI")
    parser.add_argument("--pull", action="store_true", help="Sync latest changes from origin")
    parser.add_argument("--review", action="store_true", help="Perform dry-run analysis and review code")
    parser.add_argument("--status", action="store_true", help="Print Git repository status")
    parser.add_argument("--yes", "-y", action="store_true", help="Automate pushing without confirmation prompts")
    current_branch = get_current_branch()
    parser.add_argument("--branch", default=current_branch, help=f"Target branch (default: {current_branch})")
    parser.add_argument("--release", action="store_true", help="Merge current dev changes into main, create version tags, and push")
    parser.add_argument("--rollback", action="store_true", help="Safely revert the last commit (git revert HEAD) and push")

    args = parser.parse_args()

    if args.rollback:
        rollback_last_commit()
    elif args.release:
        run_release_merge(source_branch="dev", target_branch="main")
    elif args.pull:
        pull_from_github(args.branch)
    elif args.status:
        show_status()
    elif args.review:
        push_to_github(args.branch, dry_run=True)
    else:
        push_to_github(args.branch, yes_mode=args.yes)
