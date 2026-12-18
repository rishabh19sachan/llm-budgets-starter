# llm-budgets-starter

Budgets, model routing and usage tracking for **local LLMs**, built only from open-source parts:
[LiteLLM](https://github.com/BerriAI/litellm) as the gateway, Postgres for keys and spend, and any
OpenAI-compatible model server (Ollama, vLLM, NVIDIA NIM).

![architecture](docs/architecture.png)

## Contents

- [The problem](#the-problem)
- [The solution](#the-solution)
- [What the demo shows](#what-the-demo-shows)
- [Prerequisites](#prerequisites)
- [Quick start](#quick-start)
- [How to test](#how-to-test)
- [Implementation](#implementation)
- [Use it from your own apps](#use-it-from-your-own-apps)
- [Troubleshooting](#troubleshooting)
- [Limits](#limits)

## The problem

Running models on your own GPUs looks free. It isn't. The hardware is shared, and sooner or later
someone asks "who used all of it this week?" Most setups can't answer, because:

1. **Tokens cost $0, so budgets mean nothing.** Gateways track spend in dollars. If a local model
   costs nothing per token, a $10 budget never runs out.
2. **Shared apps hide people.** A chat UI or an agent calls the model with one key, so every
   request from every person lands on that key.
3. **Apps are tied to model names.** Swapping `llama3` for a newer model means changing every app.
   And when that model is down, every app fails with it.
4. **Everyone can use everything.** The biggest, slowest model is one line of config away for any
   script in a loop.

## The solution

Put one gateway in front of all models and send every request through it.

| Problem | What the gateway does |
|---------|----------------------|
| Free tokens | Gives each model an **internal price** per token. A big model costs more, so it uses a budget faster |
| Hidden people | Gives every person or app **its own key**, grouped into **teams**. Shared apps pass the person's id in the standard `user` field |
| Apps tied to models | Apps ask for a **role** (`fast`, `smart`). The gateway maps roles to models and **falls back** to another model if one fails |
| No limits | **Budgets** per person, team and end user, reset every 30 days, and **model access** per team. Requests over budget or to a model that isn't allowed are refused before they reach the GPU |

Apps don't change. They still call an OpenAI-compatible API, just with a different URL and key.

## What the demo shows

| Who | Team | Models allowed | Budget |
|-----|------|----------------|--------|
| asha, ben | team-alpha ($0.02) | fast, smart, smart-flaky | $0.003 each |
| chen, dev | team-beta ($0.01) | fast | $0.003 each |
| shared-chat-app | none | fast | $0.02, plus $0.001 per end user |

| Model role | Points to | Internal price (per 1M tokens in / out) |
|------------|-----------|-----------------------------------------|
| `fast` | a small model, e.g. `llama3.2:3b` | $0.20 / $0.60 |
| `smart` | a big model, e.g. `nemotron-3.5-lightning:30b` | $2.00 / $6.00 |
| `smart-flaky` | a deployment that is down on purpose | falls back to `fast` |

The prices are made up and the budgets are tiny, so you hit a limit within a few requests.

## Prerequisites

| Need | Check |
|------|-------|
| Docker with the compose plugin | `docker compose version` |
| An OpenAI-compatible model server (tested with Ollama) | `curl -s http://127.0.0.1:11434/v1/models` |
| Two models pulled (or point both roles at one model) | `ollama pull llama3.2:3b` |
| Python 3.10+ (scripts use only the standard library) | `python3 --version` |
| Free ports 4100 (gateway) and 5433 (Postgres), both changeable in `.env` | `ss -ltn \| grep -E ':4100 \|:5433 '` prints nothing |

## Quick start

```bash
# 1. get the code
git clone https://github.com/rishabh19sachan/llm-budgets-starter.git
cd llm-budgets-starter

# 2. settings: random keys, then check the model names
cp .env.example .env
sed -i "s|^LITELLM_MASTER_KEY=.*|LITELLM_MASTER_KEY=sk-$(openssl rand -hex 24)|" .env
sed -i "s|^LITELLM_SALT_KEY=.*|LITELLM_SALT_KEY=sk-$(openssl rand -hex 24)|" .env
grep _MODEL= .env          # edit with: nano .env

# 3. check everything is in place
./scripts/preflight.sh

# 4. start the gateway and database
docker compose -f docker-compose.yml -f compose.hostnet.yml up -d
timeout 120 bash -c 'until curl -sf http://localhost:4100/health/liveliness >/dev/null; do sleep 3; done' && echo ready

# 5. create teams, people and keys
python3 scripts/setup.py
```

Expected output:

![setup output](docs/images/setup.png)

`compose.hostnet.yml` runs the gateway on the host network so it can reach a model server that
listens only on `127.0.0.1` (Ollama's default). If your model server listens on all interfaces,
plain `docker compose up -d` works too.

## How to test

### 1. Run the five checks

```bash
python3 scripts/demo.py
```

| # | Check | Expected |
|---|-------|----------|
| 1 | asha calls `fast` and `smart` with one key | both answer, served by `fast-local` and `smart-local` |
| 2 | dev (team-beta) calls `fast`, then `smart` | `fast` answers, `smart` is refused |
| 3 | asha calls `smart-flaky`, which is down | it still answers, served by `fast-local` |
| 4 | asha keeps calling `smart` | blocked by her budget within a few requests |
| 5 | the shared app calls as asha and as chen | both answer, tracked separately |

The script ends with `8/8 checks passed` and exits 0. Output from a real run:

![demo output](docs/images/demo.png)

Spend is recorded in the background, so the budget block can come a request or two after the
budget is crossed. In the run above, asha was blocked at request 5.

### 2. See who used what

```bash
python3 scripts/report.py
```

You should see team-alpha with spend, asha at or over 100% of her budget, team-beta with almost
nothing, and separate numbers for asha and chen under the shared app:

![report output](docs/images/report.png)

asha shows 118% because the request that crossed her budget was still allowed to finish. The
next one was refused.

### 3. Look at it in the admin UI

Open `http://<host>:4100/ui` and log in as `admin` with the `LITELLM_MASTER_KEY` from `.env`.
The **Teams** and **Virtual Keys** pages show budgets, spend and allowed models.

### Start over

```bash
docker compose -f docker-compose.yml -f compose.hostnet.yml down -v
rm -f .keys.json
```

## Implementation

```
.
├── config.yaml            # model roles, internal prices, fallback rules
├── docker-compose.yml     # Postgres + LiteLLM gateway
├── compose.hostnet.yml    # override: gateway on the host network
├── .env.example           # keys, model names, ports
├── docs/architecture.png
└── scripts/
    ├── preflight.sh       # checks Docker, keys, model server, models and ports
    ├── setup.py           # creates teams, keys, budgets and model access
    ├── demo.py            # the five checks
    ├── report.py          # spend per team, person, model and end user
    └── gw.py              # small client for the gateway API (stdlib only)
```

### Routing and fallback (`config.yaml`)

Each role is an entry in `model_list`. `model_info` holds its internal price and a fixed `id`, so
the `x-litellm-model-id` response header shows which deployment answered.

```yaml
litellm_settings:
  fallbacks: [{"smart-flaky": ["fast"]}]   # if smart-flaky fails, answer with fast
router_settings:
  num_retries: 0                           # fail over at once in the demo
```

To **load-balance**, add a second entry with the same `model_name` and a different `api_base`.
The gateway spreads requests across both.

### Budgets and access (`scripts/setup.py`)

| What | API call | Fields used |
|------|----------|-------------|
| Team | `POST /team/new` | `team_alias`, `max_budget`, `budget_duration`, `models` |
| Person | `POST /key/generate` | `team_id`, `user_id`, `max_budget`, `budget_duration`, `models` |
| Shared app | `POST /key/generate` | `key_alias`, `max_budget`, `models` |
| Person inside the shared app | `POST /customer/new` | `user_id`, `max_budget` |

Every request is checked against the key, its team and the end user before it is routed. If any
budget is used up, or the model isn't in the allowed list, the gateway refuses the request.

### Reporting (`scripts/report.py`)

Reads `/team/info`, `/key/info` (including spend per model) and `/customer/info`.

## Use it from your own apps

```bash
curl http://localhost:4100/v1/chat/completions \
  -H "Authorization: Bearer <key from .keys.json>" \
  -H "Content-Type: application/json" \
  -d '{"model": "fast", "user": "asha", "messages": [{"role": "user", "content": "hi"}]}'
```

Any OpenAI SDK works the same way: set the base URL to `http://<host>:4100/v1`.

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `Connection error` on every request | The gateway can't reach the model server. Use `compose.hostnet.yml` |
| `port is already allocated` | Set `DB_PORT=5434` or `GATEWAY_PORT=4200` in `.env` and start again |
| Model not found | `FAST_MODEL` / `SMART_MODEL` need the `openai/` prefix and an id from `/v1/models` |
| `already exists` from setup.py | Data from an earlier run is still in the database (the volume is named after the folder). See [Start over](#start-over) |
| Budget never blocks | Lower the budgets in `setup.py`, then start over |

## Tested on

- NVIDIA GB10 (aarch64), Ubuntu, Docker
- Ollama, with `llama3.2:3b` as `fast` and `nemotron-3.5-lightning:30b` as `smart`
- LiteLLM `litellm-database:main-stable`, Postgres 16
- Result: 8/8 checks passed. Model access refused with 403, budget refused with 422, fallback
  served by `fast-local`

## Limits

- Prices are made up. For real use, work them out from what the hardware costs per month divided
  by the tokens it serves.
- Calls an app makes in the background without a person's id land on the app's own key.
- No alerts or approvals. When a budget runs out, requests stop until it resets or an admin
  raises it.
- The demo runs everything on one machine with default passwords. Change them before sharing it.

## License

MIT
