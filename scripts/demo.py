#!/usr/bin/env python3
"""Five short checks against the running gateway. Each prints PASS or FAIL."""
import json
import sys
import time

from gw import KEYS_FILE, chat, is_budget_block, is_model_denied, short_error

if not KEYS_FILE.exists():
    sys.exit("No .keys.json yet. Run: python3 scripts/setup.py")
keys = json.loads(KEYS_FILE.read_text())
asha = keys["keys"]["asha"]["key"]
dev = keys["keys"]["dev"]["key"]
shared = keys["shared_app"]["key"]
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"  {'PASS' if ok else 'FAIL'}  {name}{'  - ' + detail if detail else ''}")


print("== 1. Routing by role: one key, two models")
for model in ["fast", "smart"]:
    r = chat(asha, model, "In one sentence, what is a GPU?", max_tokens=60)
    served = r.header("x-litellm-model-id") or r.body.get("model", "?")
    check(f"asha -> {model:<6}", r.ok,
          f"{r.ms} ms, served by {served}" if r.ok else short_error(r))

print("\n== 2. Model access: team-beta is only allowed 'fast'")
r = chat(dev, "fast", "Say hi.", max_tokens=10)
check("dev  -> fast   allowed", r.ok, "" if r.ok else short_error(r))
r = chat(dev, "smart", "Say hi.", max_tokens=10)
check("dev  -> smart  refused", is_model_denied(r) or (not r.ok and not is_budget_block(r)),
      f"{r.status}: {short_error(r, 90)}" if not r.ok else "was allowed, check team models")

print("\n== 3. Fallback: 'smart-flaky' is down, the gateway answers with 'fast'")
r = chat(asha, "smart-flaky", "Say hi.", max_tokens=10)
served = r.header("x-litellm-model-id") or r.body.get("model", "?")
fb = r.header("x-litellm-attempted-fallbacks")
check("asha -> smart-flaky answered", r.ok,
      f"served by {served}, fallbacks tried: {fb}" if r.ok else short_error(r))

print("\n== 4. Budget: asha uses 'smart' until her budget runs out")
blocked_at = None
for i in range(1, 16):
    r = chat(asha, "smart", f"Give me {i} short tips for clean Python.")
    if is_budget_block(r):
        blocked_at = i
        print(f"     request {i:>2}: BLOCKED ({r.status}) {short_error(r, 70)}")
        break
    if not r.ok:
        print(f"     request {i:>2}: error {r.status} {short_error(r, 90)}")
        break
    u = r.body.get("usage", {})
    print(f"     request {i:>2}: ok  in={u.get('prompt_tokens')} out={u.get('completion_tokens')}")
    time.sleep(1)  # spend is recorded in the background
check("asha stopped by her budget", blocked_at is not None,
      f"at request {blocked_at}" if blocked_at else "not blocked in 15 requests")

print("\n== 5. Shared app: one key, people tracked by the 'user' field")
for person in ["asha", "chen"]:
    r = chat(shared, "fast", "One line: what is a token?", user=person, max_tokens=40)
    check(f"shared key as {person}", r.ok, "" if r.ok else short_error(r))

print(f"\n{sum(results)}/{len(results)} checks passed. Next: python3 scripts/report.py")
sys.exit(0 if all(results) else 1)
