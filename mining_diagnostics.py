#!/usr/bin/env python3
"""
mining_diagnostics.py — Diagnose mining issues for each bot.
Tests challenge eligibility, balance thresholds, staking, and registration.

Usage:
    python mining_diagnostics.py
    python mining_diagnostics.py --bot Bot_1
    python mining_diagnostics.py --verbose
"""
import json
import sys
import uuid
import argparse
from pathlib import Path

try:
    from litcoin import Agent
    from litcoin.api import APIError
except ImportError:
    print("ERROR: litcoin package not installed. Run: pip install litcoin")
    sys.exit(1)


def load_config(path="config.json"):
    p = Path(path)
    if not p.exists():
        print(f"ERROR: Config file not found: {path}")
        print("Copy config.example.json to config.json and fill in your values.")
        sys.exit(1)
    with open(p) as f:
        return json.load(f)


def diagnose_bot(bot_cfg, min_free, verbose=False):
    """Run diagnostics on a single bot. Returns list of findings."""
    name = bot_cfg["name"]
    findings = []
    ok_count = 0
    warn_count = 0
    fail_count = 0

    def ok(msg):
        nonlocal ok_count
        ok_count += 1
        findings.append(("OK", msg))

    def warn(msg):
        nonlocal warn_count
        warn_count += 1
        findings.append(("WARN", msg))

    def fail(msg):
        nonlocal fail_count
        fail_count += 1
        findings.append(("FAIL", msg))

    try:
        agent = Agent(bot_cfg["api_key"])
        ok("API key accepted — agent initialized")
    except Exception as e:
        fail(f"API key rejected: {e}")
        return name, findings, ok_count, warn_count, fail_count

    # 1. Balance check
    try:
        bal = agent.balance()
        free = bal.get("litcoin", 0)
        if free >= min_free:
            ok(f"Free balance: {free:,.0f} LIT (above {min_free:,.0f} threshold)")
        else:
            deficit = min_free - free
            fail(f"Free balance: {free:,.0f} LIT — BELOW threshold by {deficit:,.0f}")
    except Exception as e:
        fail(f"Balance check failed: {e}")
        free = 0

    # 2. Staking check
    try:
        stk = agent.stake_info()
        tier = stk.get("tier", 0)
        staked = stk.get("amount", 0)
        if tier > 0:
            ok(f"Staked: tier {tier}, {staked:,.0f} LIT")
        else:
            warn("Not staked — no mining boost active")
    except Exception as e:
        warn(f"Staking info unavailable: {e}")

    # 3. Mining boost
    try:
        boost = agent.mining_boost()
        if boost > 0:
            ok(f"Mining boost: {boost/100:.0f}%")
        else:
            warn("Mining boost: 0% — stake to earn boost")
    except Exception as e:
        if verbose:
            warn(f"Boost check failed: {e}")

    # 4. Challenge test (the real mining eligibility check)
    nonce = uuid.uuid4().hex[:32]
    try:
        ch = agent.api.get_challenge(nonce, agent.auth.token)
        earned = ch.get("earnedToday", 0)
        cap = ch.get("dailyCap", 0)

        if ch.get("capped"):
            warn(f"Daily cap reached: {earned:,.0f}/{cap:,.0f} — will reset at midnight UTC")
        elif ch.get("poolExhausted"):
            warn("Mining pool exhausted — wait for next emission cycle")
        else:
            ok(f"Challenge received — mining operational (earned {earned:,.0f}/{cap:,.0f})")
    except APIError as e:
        msg = str(e.message) if hasattr(e, "message") else str(e)
        if "Insufficient" in msg:
            fail(f"Challenge BLOCKED: Insufficient balance (need {min_free:,.0f} free LIT)")
        else:
            fail(f"Challenge error: {msg}")
    except Exception as e:
        fail(f"Challenge test failed: {e}")

    # 5. Status/claimable check
    try:
        status = agent.status()
        claimable = status.get("claimable", 0)
        if claimable > 0:
            warn(f"Unclaimed rewards: {claimable:,.0f} LIT — run claim_rewards.py")
        elif verbose:
            ok("No pending claims")
    except Exception as e:
        if verbose:
            warn(f"Status check failed: {e}")

    return name, findings, ok_count, warn_count, fail_count


def main():
    parser = argparse.ArgumentParser(description="LITCOIN mining diagnostics")
    parser.add_argument("--config", default="config.json", help="Path to config file")
    parser.add_argument("--bot", default=None, help="Target a specific bot by name")
    parser.add_argument("--verbose", action="store_true", help="Show all checks including passes")
    args = parser.parse_args()

    config = load_config(args.config)
    bots = [b for b in config.get("bots", []) if b.get("enabled", True)]
    min_free = config.get("mining", {}).get("min_free_balance", 5_000_000)

    if args.bot:
        bots = [b for b in bots if b["name"] == args.bot]
        if not bots:
            print(f"ERROR: Bot '{args.bot}' not found in config.")
            sys.exit(1)

    print(f"\n{'='*60}")
    print(f" Mining Diagnostics — threshold: {min_free:,.0f} free LIT")
    print(f"{'='*60}")

    fleet_ok = 0
    fleet_warn = 0
    fleet_fail = 0

    for bot_cfg in bots:
        name, findings, oks, warns, fails = diagnose_bot(bot_cfg, min_free, args.verbose)
        fleet_ok += oks
        fleet_warn += warns
        fleet_fail += fails

        status_icon = "✓" if fails == 0 else "✗"
        print(f"\n  {status_icon} {name}  ({oks} ok, {warns} warn, {fails} fail)")

        for level, msg in findings:
            if level == "OK" and not args.verbose:
                continue
            prefix = {"OK": "  ✓", "WARN": "  ⚠", "FAIL": "  ✗"}[level]
            print(f"    {prefix} {msg}")

    print(f"\n{'─'*60}")
    print(f"  Fleet summary: {fleet_ok} ok, {fleet_warn} warnings, {fleet_fail} failures")
    if fleet_fail == 0:
        print("  All bots are mining-ready.")
    else:
        print("  Fix the failures above to restore mining.")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
