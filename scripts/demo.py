#!/usr/bin/env python3
"""1) One person keeps asking until their budget stops them.
   2) Two people use the same shared key; passing `user` keeps their usage apart."""
import json
import time

from gw import KEYS_FILE, chat, is_budget_block

keys = json.loads(KEYS_FILE.read_text())

print("== 1. Personal budget: asha asks until she is stopped")
asha = keys["keys"]["asha"]["key"]
for i in range(1, 41):
    status, body = chat(asha, f"Give me {i} short tips for writing clean Python.")
    if is_budget_block(status, body):
        print(f"  request {i:>2}: BLOCKED ({status}) budget exceeded")
        break
    if status >= 300:
        print(f"  request {i:>2}: error {status}: {json.dumps(body)[:200]}")
        break
    u = body.get("usage", {})
    print(f"  request {i:>2}: ok  tokens in={u.get('prompt_tokens')} out={u.get('completion_tokens')}")
    time.sleep(0.5)  # spend is written in the background; give it a moment
else:
    print("  not blocked after 40 requests - lower the budget in setup.py")

print("\n== 2. Shared app key: same key, two people")
shared = keys["shared_app"]["key"]
for person in ["asha", "chen", "chen"]:
    status, body = chat(shared, "One line: what is a token?", user=person)
    print(f"  {person:<5} -> {status}{' (budget)' if is_budget_block(status, body) else ''}")
print("\nNow run: python3 scripts/report.py")
