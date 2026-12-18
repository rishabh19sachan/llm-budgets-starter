#!/usr/bin/env python3
"""Who used how much: per team, per person, per end user of the shared app."""
import json

from gw import KEYS_FILE, call

keys = json.loads(KEYS_FILE.read_text())


def money(x):
    return f"${(x or 0):.5f}"


print(f"{'TEAM':<14}{'SPEND':>12}{'BUDGET':>12}")
for team, tid in keys["teams"].items():
    s, b = call("GET", f"/team/info?team_id={tid}")
    ti = b.get("team_info", {}) if s < 300 else {}
    print(f"{team:<14}{money(ti.get('spend')):>12}{money(ti.get('max_budget')):>12}")

print(f"\n{'PERSON (own key)':<20}{'SPEND':>12}{'BUDGET':>12}")
for person, k in keys["keys"].items():
    s, b = call("GET", f"/key/info?key={k['key']}")
    info = b.get("info", {}) if s < 300 else {}
    print(f"{person:<20}{money(info.get('spend')):>12}{money(info.get('max_budget')):>12}")

s, b = call("GET", f"/key/info?key={keys['shared_app']['key']}")
info = b.get("info", {}) if s < 300 else {}
print(f"\n{'shared-chat-app':<20}{money(info.get('spend')):>12}{money(info.get('max_budget')):>12}")
for person in ["asha", "chen"]:
    s, b = call("GET", f"/customer/info?end_user_id={person}")
    spend = b.get("spend") if s < 300 else None
    print(f"  as end user {person:<7}{money(spend) if spend is not None else '   n/a':>12}")
