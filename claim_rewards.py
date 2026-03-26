#!/usr/bin/env python3
"""
claim_rewards.py — Claim pending mining and staking rewards for all bots.
Shows claimable amounts before and after claiming.

Usage:
    python claim_rewards.py
    python claim_rewards.py --bot Bot_1
    python claim_rewards.py --dry-run
"""
import json
import sys
import argparse
from pathlib import Path

try:
    from litcoin import Agent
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


def main():
    parser = argparse.ArgumentParser(description="Claim LITCOIN rewards")
    parser.add_argument("--config", default="config.json", help="Path to config file")
    parser.add_argument("--bot", default=None, help="Target a specific bot by name")
    parser.add_argument("--dry-run", action="store_true", help="Show claimable amounts without claiming")
    args = parser.parse_args()

    config = load_config(args.config)
    bots = [b for b in config.get("bots", []) if b.get("enabled", True)]

    if args.bot:
        bots = [b for b in bots if b["name"] == args.bot]
        if not bots:
            print(f"ERROR: Bot '{args.bot}' not found in config.")
            sys.exit(1)

    mode = "DRY RUN" if args.dry_run else "CLAIMING"
    print(f"\n{'='*50}")
    print(f" Claim Rewards — {mode}")
    print(f"{'='*50}")

    total_claimed = 0

    for bot_cfg in bots:
        name = bot_cfg["name"]
        try:
            agent = Agent(bot_cfg["api_key"])

            # Check claimable
            status = agent.status()
            claimable = status.get("claimable", 0)
            total_earned = status.get("totalEarned", 0)

            if claimable == 0:
                print(f"\n  {name}: Nothing to claim (total earned: {total_earned:,.0f})")
                continue

            print(f"\n  {name}: {claimable:,.0f} LIT claimable")

            if not args.dry_run:
                result = agent.claim()
                print(f"  {name}: Claimed! {result}")
                total_claimed += claimable

        except Exception as e:
            print(f"\n  {name}: ERROR — {e}")

    print(f"\n{'─'*50}")
    if args.dry_run:
        print("  Dry run complete. No claims were made.")
    else:
        print(f"  Total claimed: {total_claimed:,.0f} LIT")
    print(f"{'='*50}\n")


if __name__ == "__main__":
    main()
