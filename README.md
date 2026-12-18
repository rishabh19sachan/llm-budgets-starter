# llm-budgets-starter

Per-team and per-person token budgets for a **local** LLM, built only from open-source parts:
LiteLLM as the gateway, Postgres for keys and spend, and any OpenAI-compatible model server
(Ollama, vLLM, NIM).

![architecture](docs/architecture.png)

## The problem

Running a model on your own GPU looks free. It isn't. The GPU is shared, and sooner or later
someone asks "who used all of it this week?" Most setups can't answer that, for three reasons:

1. **Tokens cost $0, so budgets mean nothing.** Gateways count spend in dollars. If a local model
   costs nothing per token, a $10 budget never runs out.
2. **Shared apps hide people.** A chat UI or an agent calls the model with one key, so every
   request from every person lands on that one key.
3. **No limits by default.** One script in a loop can take the whole box, and you find out when
   everyone else's requests get slow.

## The solution

Put one gateway in front of the model and send every request through it.

- **Give tokens an internal price.** Even a made-up one. A budget becomes a real limit, and
  spend can be compared across teams.
- **Give every person or app its own key**, grouped into teams. Each key and each team has a
  budget that resets every 30 days.
- **For shared apps, pass the person's id** in the standard `user` field of each request. The
  gateway then tracks and limits each person separately, even on one key.
- **Refuse requests over budget** at the gateway, before they reach the GPU.
- **Report who used what** per team, per key and per end user.

Your apps don't change. They still call an OpenAI-compatible API, just with a different URL
and key.

## Prerequisites

| Need | Check |
|------|-------|
| Docker with the compose plugin | `docker compose version` |
| A local model server with an OpenAI-compatible API (I used Ollama) | `curl -s http://localhost:11434/v1/models` |
| Python 3.10+ (the scripts use only the standard library) | `python3 --version` |
| Free ports: 4100 for the gateway, 5433 for Postgres (both can be changed in `.env`) | `ss -ltn \| grep -E ':4100 \|:5433 '` should print nothing |

## Implementation

```
.
├── docker-compose.yml     # Postgres + LiteLLM gateway (container network)
├── compose.hostnet.yml    # override: gateway on the host network, for models on 127.0.0.1
├── config.yaml            # the model, and its internal price per token
├── .env.example           # keys, model name, ports
└── scripts/
    ├── gw.py              # small client for the gateway API (stdlib only)
    ├── setup.py           # creates teams, people, keys and budgets
    ├── demo.py            # spends until a budget says no; shows a shared key with user ids
    └── report.py          # spend per team, per person, per end user
```

**Pricing** (`config.yaml`). The model is listed once as `local-model`, with `input_cost_per_token`
and `output_cost_per_token` under `model_info`. The demo uses $0.50 per 1M input tokens and
$1.50 per 1M output tokens.

**Budgets** (`scripts/setup.py`) use the gateway's admin API:

| What | API call | Demo budget |
|------|----------|-------------|
| Team | `POST /team/new` with `max_budget`, `budget_duration` | $0.02 per team |
| Person | `POST /key/generate` with `team_id`, `user_id`, `max_budget` | $0.001 each |
| Shared app | `POST /key/generate` with no team | $0.02 |
| Person inside the shared app | `POST /customer/new` with `user_id`, `max_budget` | $0.0008 each |

The budgets are tiny on purpose so you hit a limit within a few requests.

**Enforcement.** On every request the gateway checks the key, team and end-user budgets. If any
is used up it refuses the request with a budget error and never calls the model. Spend is
written to Postgres in the background, so the refusal can come a request or two after the
budget is crossed.

**Reporting** (`scripts/report.py`) reads `/team/info`, `/key/info` and `/customer/info`. The same
data is in LiteLLM's built-in admin UI.

## Run it

```bash
git clone https://github.com/rishabh19sachan/llm-budgets-starter.git
cd llm-budgets-starter

# 1. settings: random keys, and your model id with the openai/ prefix
cp .env.example .env
sed -i "s|^LITELLM_MASTER_KEY=.*|LITELLM_MASTER_KEY=sk-$(openssl rand -hex 24)|" .env
sed -i "s|^LITELLM_SALT_KEY=.*|LITELLM_SALT_KEY=sk-$(openssl rand -hex 24)|" .env
nano .env        # set MODEL_NAME, e.g. openai/nemotron-3.5-lightning:30b

# 2. start (host network, works when Ollama listens only on 127.0.0.1)
docker compose -f docker-compose.yml -f compose.hostnet.yml up -d
timeout 120 bash -c 'until curl -sf http://localhost:4100/health/liveliness >/dev/null; do sleep 3; done' && echo ready

# 3. teams, people, keys
python3 scripts/setup.py

# 4. spend until a budget says no
python3 scripts/demo.py

# 5. who used what
python3 scripts/report.py
```

If your model server already listens on all interfaces, you can use the plain
`docker compose up -d`, and set `MODEL_API_BASE` in `.env`.

### Admin UI

Open `http://<host>:4100/ui`. Log in as `admin` with the `LITELLM_MASTER_KEY` from `.env`.
The Teams and Virtual Keys pages show budgets and spend.

### Use it from your own apps

Point any OpenAI-compatible client at `http://<host>:4100/v1`, with a key from `.keys.json` and
model `local-model`. In a shared app, add `"user": "<person id>"` to each request.

### Clean up

```bash
docker compose -f docker-compose.yml -f compose.hostnet.yml down -v
```

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `Connection error` on every request | The gateway can't reach the model. Use `compose.hostnet.yml` (above) |
| `port is already allocated` | Set `DB_PORT=5434` or `GATEWAY_PORT=4200` in `.env` and start again |
| Model-not-found error | `MODEL_NAME` needs the `openai/` prefix and the exact id from `/v1/models` |
| Budget never blocks | Lower the budgets in `setup.py`, then `down -v` and run `setup.py` again |

## Tested on

- NVIDIA GB10 (aarch64), Ubuntu, Docker
- Ollama serving `nemotron-3.5-lightning:30b`
- LiteLLM `litellm-database:main-stable`, Postgres 16

## Limits of this demo

- Prices are made up. For real use, work them out from what the hardware costs per month
  divided by the tokens it serves.
- Calls an app makes in the background, without a person's id, land on the app's own key.
- No alerts or approvals. When a budget runs out, requests stop until it resets or an admin
  raises it.

MIT License
