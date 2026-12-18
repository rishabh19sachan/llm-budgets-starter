#!/usr/bin/env python3
"""Create two teams with different budgets and model access, a key per person,
and one shared key for an app many people use. Keys are saved to .keys.json."""
import json
import sys

from gw import KEYS_FILE, call

TEAMS = {
    "team-alpha": {"budget": 0.02, "models": ["fast", "smart", "smart-flaky"],
                   "people": {"asha": 0.003, "ben": 0.003}},
    "team-beta": {"budget": 0.01, "models": ["fast"],
                  "people": {"chen": 0.003, "dev": 0.003}},
}
SHARED_APP = {"budget": 0.02, "models": ["fast"]}
PER_PERSON_IN_SHARED_APP = 0.001


RESET = ("  docker compose -f docker-compose.yml -f compose.hostnet.yml down -v\n"
         "  rm -f .keys.json\n"
         "  docker compose -f docker-compose.yml -f compose.hostnet.yml up -d")


def must(r, what):
    if not r.ok:
        if "already exists" in r.text:
            sys.exit(f"\n{what}: data from an earlier run is still in the database.\n"
                     f"Start over with:\n{RESET}")
        sys.exit(f"{what} failed ({r.status}): {r.text[:400]}")
    return r.body


if KEYS_FILE.exists():
    sys.exit(f"{KEYS_FILE.name} already exists, so setup has run before. Start over with:\n{RESET}")

r = call("GET", "/team/list")
if r.ok and any(t.get("team_alias") in TEAMS for t in (r.body if isinstance(r.body, list) else [])):
    sys.exit(f"The database already has the demo teams from an earlier run. Start over with:\n{RESET}")

out = {"teams": {}, "keys": {}, "shared_app": {}}
print(f"{'WHAT':<22}{'BUDGET':>9}   MODELS")
for team, cfg in TEAMS.items():
    t = must(call("POST", "/team/new", {"team_alias": team, "max_budget": cfg["budget"],
                                        "budget_duration": "30d", "models": cfg["models"]}),
             f"create {team}")
    out["teams"][team] = t["team_id"]
    print(f"{'team ' + team:<22}{'$' + str(cfg['budget']):>9}   {', '.join(cfg['models'])}")
    for person, budget in cfg["people"].items():
        k = must(call("POST", "/key/generate", {
            "team_id": t["team_id"], "user_id": person, "key_alias": f"{team}-{person}",
            "max_budget": budget, "budget_duration": "30d", "models": cfg["models"]}),
            f"key for {person}")
        out["keys"][person] = {"team": team, "key": k["key"]}
        print(f"{'  key ' + person:<22}{'$' + str(budget):>9}   same as team")

k = must(call("POST", "/key/generate", {"key_alias": "shared-chat-app",
                                        "max_budget": SHARED_APP["budget"],
                                        "budget_duration": "30d",
                                        "models": SHARED_APP["models"]}), "shared app key")
out["shared_app"]["key"] = k["key"]
print(f"{'key shared-chat-app':<22}{'$' + str(SHARED_APP['budget']):>9}   "
      f"{', '.join(SHARED_APP['models'])}  (one key, many people)")

for person in ["asha", "chen"]:
    r = call("POST", "/customer/new", {"user_id": person, "max_budget": PER_PERSON_IN_SHARED_APP})
    print(f"{'  end user ' + person:<22}{'$' + str(PER_PERSON_IN_SHARED_APP):>9}   "
          f"{'' if r.ok else f'(skipped: {r.status})'}")

KEYS_FILE.write_text(json.dumps(out, indent=2))
print(f"\nSaved keys to {KEYS_FILE.name}. Next: python3 scripts/demo.py")
