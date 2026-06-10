# C:\Users\sanaskri\Desktop\main_bot\scripts\dev_agent.py
# CLI Interface for the Developer Agent Suite

import os
import sys
import argparse
from pathlib import Path

# Ensure project root is on the path
BASE_DIR = Path(__file__).parent.parent.resolve()
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# Fix Windows console encoding for emoji logging
if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

from agents.dev_agent import DependencyAgent, AuditAgent, AdvisorAgent, FixerAgent

# Color codes compatible with Windows Terminal
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
CYAN = "\033[96m"
MAGENTA = "\033[95m"
RESET = "\033[0m"
BOLD = "\033[1m"


def print_header(title: str):
    print("\n" + "=" * 65)
    print(f"{BOLD}{CYAN}  {title}{RESET}")
    print("=" * 65)


def run_system_check():
    print_header("System & Dependency Status Check")
    agent = DependencyAgent()
    report = agent.check_system()

    # Python Check
    py_info = report["python"]
    if py_info["installed"]:
        print(f"  {GREEN}✓{RESET} Python: Installed ({py_info['version']})")
    else:
        print(f"  {RED}✗{RESET} Python: Not Found! -> {py_info['action']}")

    # Git Check
    git_info = report["git"]
    if git_info["installed"]:
        print(f"  {GREEN}✓{RESET} Git: Installed ({git_info['version']})")
    else:
        print(f"  {YELLOW}⚠{RESET} Git: Not Found! -> {git_info['action']}")

    # MT5 Terminal Check
    mt5_info = report["mt5_terminal"]
    if mt5_info["installed"]:
        print(f"  {GREEN}✓{RESET} MT5 Terminal: Found on local machine")
    else:
        print(f"  {YELLOW}⚠{RESET} MT5 Terminal: Not Found! -> {mt5_info['action']}")

    # Pip packages
    print(f"\n  {BOLD}Pip Library Packages:{RESET}")
    missing_any = False
    for pkg, p_info in report["pip_packages"].items():
        if p_info["installed"]:
            print(f"    {GREEN}✓{RESET} {pkg:<15} - Installed")
        else:
            print(f"    {RED}✗{RESET} {pkg:<15} - Missing -> Run: {BOLD}{p_info['action']}{RESET}")
            missing_any = True

    if missing_any:
        print(f"\n  {YELLOW}👉 Notice: Run 'python scratch/install_python.ps1' to automatically configure the virtual environment.{RESET}")
    else:
        print(f"\n  {GREEN}🎉 All dependencies and software verified successfully!{RESET}")


def run_audit(apply_fixes: bool = False):
    print_header("Codebase Audit & Bug Detection")
    agent = AuditAgent()
    issues = agent.run_audit()

    if not issues:
        print(f"  {GREEN}🎉 No syntax errors, deprecated patterns, or database schema bugs found!{RESET}")
        return

    # Sort issues by severity
    sev_order = {"CRITICAL": 0, "WARNING": 1, "INFO": 2}
    sorted_issues = sorted(issues, key=lambda x: sev_order.get(x["severity"], 3))

    print(f"  Found {len(issues)} codebase issue(s):\n")
    for iss in sorted_issues:
        color = RED if iss["severity"] == "CRITICAL" else YELLOW if iss["severity"] == "WARNING" else CYAN
        icon = "🔴" if iss["severity"] == "CRITICAL" else "🟡" if iss["severity"] == "WARNING" else "🔵"
        print(f"  {icon} {BOLD}{color}{iss['severity']}{RESET} | File: `{iss['file']}`")
        print(f"     └─ Category: {iss['category']}")
        print(f"     └─ Description: {iss['description']}\n")

    if apply_fixes:
        run_fixes(issues)


def run_suggestions():
    print_header("Developer Recommendations & Enhancements")
    audit_agent = AuditAgent()
    issues = audit_agent.run_audit()

    advisor = AdvisorAgent()
    suggestions = advisor.generate_suggestions(issues)

    for idx, sug in enumerate(suggestions, 1):
        print(f"  {idx}. {sug}")
    print()


def run_fixes(predefined_issues=None):
    print_header("Code Auto-Repair Execution")
    if predefined_issues is None:
        audit_agent = AuditAgent()
        predefined_issues = audit_agent.run_audit()

    fixer = FixerAgent()
    repaired = fixer.apply_code_patches(predefined_issues)

    if not repaired:
        print("  No automatic patches were applicable or needed.")
    else:
        print(f"  Applied {len(repaired)} code repairs:")
        for rep in repaired:
            print(f"    {GREEN}✓{RESET} {rep}")
    print()


def main():
    parser = argparse.ArgumentParser(description="Developer Agent CLI Runner")
    parser.add_argument("--check-system", action="store_true", help="Run system and pip library checks")
    parser.add_argument("--audit", action="store_true", help="Audit the codebase for bugs and warnings")
    parser.add_argument("--suggest", action="store_true", help="Display architectural suggestions")
    parser.add_argument("--fix", action="store_true", help="Run codebase audit and automatically fix deprecated patterns")

    args = parser.parse_args()

    # If no flags are provided, run all check/audit stages in sequence (read-only)
    if not (args.check_system or args.audit or args.suggest or args.fix):
        run_system_check()
        run_audit(apply_fixes=False)
        run_suggestions()
    else:
        if args.check_system:
            run_system_check()
        if args.audit:
            run_audit(apply_fixes=False)
        if args.suggest:
            run_suggestions()
        if args.fix:
            run_fixes()


if __name__ == "__main__":
    main()
