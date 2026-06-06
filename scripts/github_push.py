"""
github_push.py
==============
Automated GitHub push script for the trading bot project.
Future-proof: automatically stages all new files correctly.

Usage:
    python scripts/github_push.py --message "Your commit message"
    python scripts/github_push.py --message "Add new strategy" --branch main
    python scripts/github_push.py --auto  # Uses auto-generated message

Run this whenever you want to push changes to GitHub.
"""

import os
import sys
import subprocess
import argparse
from datetime import datetime

# Project root
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def run_git(command, capture=True):
    """Run a git command and return output"""
    result = subprocess.run(
        command,
        cwd=ROOT,
        shell=True,
        capture_output=capture,
        text=True
    )
    if result.returncode != 0 and result.stderr:
        print(f"  [GIT WARNING] {result.stderr.strip()}")
    return result.stdout.strip() if capture else result.returncode

def check_git_installed():
    """Verify git is available"""
    result = subprocess.run("git --version", shell=True, capture_output=True)
    if result.returncode != 0:
        print("[ERROR] Git is not installed. Install from: https://git-scm.com/")
        sys.exit(1)

def check_git_repo():
    """Check if this is a git repository"""
    git_dir = os.path.join(ROOT, ".git")
    if not os.path.exists(git_dir):
        print("[SETUP] No git repository found. Initializing...")
        run_git("git init", capture=False)
        print("[OK] Git repository initialized")
        return False
    return True

def check_remote():
    """Check if GitHub remote is configured"""
    remotes = run_git("git remote -v")
    if "origin" not in remotes:
        print("\n[SETUP] No GitHub remote configured yet.")
        print("Please run this command first to add your GitHub repository:")
        print("  git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git")
        print("\nThen run this script again.")
        return False
    return True

def get_changed_files():
    """Get list of files that have changed"""
    status = run_git("git status --porcelain")
    if not status:
        return []
    
    files = []
    for line in status.split('\n'):
        if line.strip():
            files.append(line.strip())
    return files

def generate_auto_message(changed_files):
    """Generate an intelligent commit message based on what changed"""
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    
    # Count file types
    py_files = [f for f in changed_files if '.py' in f]
    strategy_files = [f for f in changed_files if 'strateg' in f.lower()]
    agent_files = [f for f in changed_files if 'agent' in f.lower()]
    config_files = [f for f in changed_files if 'config' in f.lower() or '.json' in f]
    
    parts = []
    if strategy_files:
        parts.append(f"update {len(strategy_files)} strategies")
    if agent_files:
        parts.append(f"update {len(agent_files)} agents")
    if config_files:
        parts.append(f"update config")
    if py_files and not parts:
        parts.append(f"update {len(py_files)} Python files")
    if not parts:
        parts.append(f"update {len(changed_files)} files")
    
    return f"[{now}] {', '.join(parts)}"

def push_to_github(message, branch="main"):
    """Main push function"""
    print("\n" + "="*50)
    print("  GITHUB PUSH — AI Trading Bot")
    print("="*50)
    
    # Check prerequisites
    check_git_installed()
    is_existing_repo = check_git_repo()
    
    if not check_remote():
        return False
    
    # Check what's changed
    changed = get_changed_files()
    if not changed:
        print("\n[INFO] Nothing to commit — working tree is clean")
        print("No changes detected since last push.")
        return True
    
    print(f"\n[INFO] {len(changed)} file(s) changed:")
    for f in changed[:10]:  # Show first 10
        print(f"  {f}")
    if len(changed) > 10:
        print(f"  ... and {len(changed) - 10} more")
    
    # Stage all changes
    print("\n[GIT] Staging all changes...")
    run_git("git add .", capture=False)
    
    # Commit
    print(f"[GIT] Committing: '{message}'")
    result = run_git(f'git commit -m "{message}"', capture=False)
    
    # Push
    print(f"[GIT] Pushing to GitHub (branch: {branch})...")
    push_result = subprocess.run(
        f"git push origin {branch}",
        cwd=ROOT,
        shell=True,
        capture_output=True,
        text=True
    )
    
    if push_result.returncode == 0:
        print("\n✅ Successfully pushed to GitHub!")
        print(f"   Branch: {branch}")
        print(f"   Message: {message}")
        print(f"   Files: {len(changed)} changes")
        
        # Log the push
        log_dir = os.path.join(ROOT, "logs")
        os.makedirs(log_dir, exist_ok=True)
        log_file = os.path.join(log_dir, "github_push.log")
        with open(log_file, "a") as f:
            f.write(f"{datetime.now()} | {branch} | {len(changed)} files | {message}\n")
        
        return True
    else:
        print(f"\n❌ Push failed: {push_result.stderr}")
        print("\nCommon fixes:")
        print("  1. Run: git pull origin main --rebase")
        print("  2. Check your internet connection")
        print("  3. Verify your GitHub credentials")
        return False

def setup_first_time():
    """First-time GitHub setup guide"""
    print("\n" + "="*50)
    print("  FIRST TIME GITHUB SETUP")
    print("="*50)
    print("""
Step 1: Create a GitHub repository
  → Go to: https://github.com/new
  → Name: trading-bot (or any name)
  → Set to PRIVATE (your code is valuable!)
  → Do NOT add README (we have one)
  → Click 'Create repository'

Step 2: Connect your local project
  Run these commands in your terminal:
  
  cd C:\\Users\\sanaskri\\Desktop\\main_bot
  git init
  git remote add origin https://github.com/YOUR_USERNAME/trading-bot.git
  git branch -M main

Step 3: First push (run this script)
  python scripts/github_push.py --message "Initial commit: AI Trading Bot"

Step 4: Future pushes (anytime you make changes)
  python scripts/github_push.py --auto
  OR
  python scripts/github_push.py --message "Add Precision Price Action strategy"
""")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Push trading bot to GitHub")
    parser.add_argument("--message", "-m", type=str, help="Commit message")
    parser.add_argument("--branch", "-b", type=str, default="main", help="Branch name")
    parser.add_argument("--auto", action="store_true", help="Auto-generate commit message")
    parser.add_argument("--setup", action="store_true", help="Show first-time setup guide")
    
    args = parser.parse_args()
    
    if args.setup:
        setup_first_time()
    elif args.auto:
        changed = get_changed_files()
        message = generate_auto_message(changed)
        push_to_github(message, args.branch)
    elif args.message:
        push_to_github(args.message, args.branch)
    else:
        # Default: auto message
        changed = get_changed_files()
        message = generate_auto_message(changed)
        print(f"Auto message: {message}")
        confirm = input("Push with this message? (y/n): ")
        if confirm.lower() == 'y':
            push_to_github(message, args.branch)
        else:
            print("Cancelled. Use --message 'your message' to set custom message.")
