#!/usr/bin/env python3
"""Create 2 teams x 2 people, each with a monthly budget, plus one shared key
for an app (like a chat UI) that many people use. Keys go to .keys.json."""
import json
import sys

from gw import KEYS_FILE, call

TEAMS = {
    "team-alpha": {"budget": 0.02, "people": {"asha": 0.001, "ben": 0.001}},
    "team-beta": {"budget": 0.02, "people": {"chen": 0.001, "dev": 0.001}},
}
SHARED_APP_BUDGET = 0.02
PER_PERSON_IN_SHARED_APP = 0.0008


def must(status, body, what):
    if status >= 300:
        sys.exit(f"{what} failed ({status}): {json.dumps(body)[:400]}")
    return body


out = {"teams": {}, "keys": {}, "shared_app": {}}
for team, cfg in TEAMS.items():
    t = must(*call("POST", "/team/new", {"team_alias": team, "max_budget": cfg["budget"],
                                         "budget_duration": "30d"}), f"create {team}")
    out["teams"][team] = t["team_id"]
    print(f"team  {team:<11} budget ${cfg['budget']}")
    for person, budget in cfg["people"].items():
        k = must(*call("POST", "/key/generate", {
            "team_id": t["team_id"], "user_id": person, "key_alias": f"{team}-{person}",
            "max_budget": budget, "budget_duration": "30d", "models": ["local-model"]}),
            f"key for {person}")
        out["keys"][person] = {"team": team, "key": k["key"]}
        print(f"  key {person:<6} budget ${budget}")

k = must(*call("POST", "/key/generate", {"key_alias": "shared-chat-app",
                                         "max_budget": SHARED_APP_BUDGET,
                                         "budget_duration": "30d",
                                         "models": ["local-model"]}), "shared app key")
out["shared_app"]["key"] = k["key"]
print(f"key   shared-chat-app budget ${SHARED_APP_BUDGET} (many people, one key)")

for person in ["asha", "chen"]:
    s, b = call("POST", "/customer/new", {"user_id": person,
                                          "max_budget": PER_PERSON_IN_SHARED_APP})
    print(f"  end user {person:<6} budget ${PER_PERSON_IN_SHARED_APP} "
          f"{'ok' if s < 300 else f'(skipped: {s})'}")

KEYS_FILE.write_text(json.dumps(out, indent=2))
print(f"\nsaved keys to {KEYS_FILE.name}")
