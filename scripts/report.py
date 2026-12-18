#!/usr/bin/env python3
"""Who used how much: per team, per person (and per model), per end user of the shared app."""
import json
import sys
import time

from gw import KEYS_FILE, call

if not KEYS_FILE.exists():
    sys.exit("No .keys.json yet. Run: python3 scripts/setup.py")
keys = json.loads(KEYS_FILE.read_text())

# The gateway enforces budgets from memory and writes spend to Postgres in batches.
# Wait a few seconds after the demo so the numbers below are complete.
print("waiting 15 s for spend to be written...\n")
time.sleep(15)


def money(x):
    return f"${(x or 0):.5f}" if x is not None else "     n/a"


def pct(spend, budget):
    return f"{100 * (spend or 0) / budget:5.0f}%" if budget else "     -"


print(f"{'TEAM':<16}{'SPEND':>11}{'BUDGET':>11}{'USED':>7}")
for team, tid in keys["teams"].items():
    r = call("GET", f"/team/info?team_id={tid}")
    ti = r.body.get("team_info", {}) if r.ok else {}
    print(f"{team:<16}{money(ti.get('spend')):>11}{money(ti.get('max_budget')):>11}"
          f"{pct(ti.get('spend'), ti.get('max_budget')):>7}")

print(f"\n{'PERSON':<16}{'SPEND':>11}{'BUDGET':>11}{'USED':>7}   BY MODEL")
for person, k in keys["keys"].items():
    r = call("GET", f"/key/info?key={k['key']}")
    info = r.body.get("info", {}) if r.ok else {}
    by_model = info.get("model_spend") or {}
    models = ", ".join(f"{m} {money(s).strip()}" for m, s in by_model.items())
    print(f"{person:<16}{money(info.get('spend')):>11}{money(info.get('max_budget')):>11}"
          f"{pct(info.get('spend'), info.get('max_budget')):>7}   {models}")

r = call("GET", f"/key/info?key={keys['shared_app']['key']}")
info = r.body.get("info", {}) if r.ok else {}
print(f"\n{'shared-chat-app':<16}{money(info.get('spend')):>11}{money(info.get('max_budget')):>11}"
      f"{pct(info.get('spend'), info.get('max_budget')):>7}")
for person in ["asha", "chen"]:
    r = call("GET", f"/customer/info?end_user_id={person}")
    print(f"  as {person:<11}{money(r.body.get('spend') if r.ok else None):>11}")
