# llm-budgets-starter

Per-team and per-person token budgets for a **local** LLM, using only open-source parts:
LiteLLM as the gateway, Postgres for keys and spend, and any OpenAI-compatible model server
(Ollama, vLLM, NIM).

Two problems I wanted to show:

1. **Local models are free, so budgets mean nothing.** A $10 budget never runs out if every token
   costs $0. The fix is to give tokens an internal price in `config.yaml`. Now a budget is a real
   limit, and spend is comparable across teams.
2. **Shared apps hide who used what.** When a chat UI or an agent talks to the model with one key,
   all usage lands on that key. If the app passes the person's id in the `user` field, the gateway
   can track and limit each person separately.

```
 asha ─┐ own key ($0.004)  ─┐
 ben  ─┘                    ├─ team-alpha ($0.02) ─┐
 chen ─┐ own key            ├─ team-beta  ($0.02) ─┼─> gateway (LiteLLM) ──> local model
 dev  ─┘                   ─┘                      │     price per token
 chat app ── one shared key + user=<person> ───────┘     spend in Postgres
```

## Prerequisites

- Docker with the compose plugin (`docker compose version`)
- A local model server with an OpenAI-compatible API. I used Ollama:
  `curl -s http://localhost:11434/v1/models`
- Python 3.10+ (scripts use the standard library only)

## Run it

```bash
git clone https://github.com/rishabh19sachan/llm-budgets-starter.git
cd llm-budgets-starter

# 1. settings
cp .env.example .env
sed -i "s|^LITELLM_MASTER_KEY=.*|LITELLM_MASTER_KEY=sk-$(openssl rand -hex 24)|" .env
sed -i "s|^LITELLM_SALT_KEY=.*|LITELLM_SALT_KEY=sk-$(openssl rand -hex 24)|" .env
# set MODEL_NAME to your model id with the openai/ prefix, e.g. openai/llama3.1
nano .env

# 2. start the gateway (port 4100) and wait until it answers
docker compose up -d
until curl -sf http://localhost:4100/health/liveliness >/dev/null; do sleep 3; done; echo ready

# 3. teams, people, keys
python3 scripts/setup.py

# 4. use it until a budget says no
python3 scripts/demo.py

# 5. who used how much
python3 scripts/report.py
```

The budgets in `setup.py` are tiny on purpose, so you hit one in a few requests. Spend is written
in the background, so the block can come a request or two after the budget is crossed.

Clean up: `docker compose down -v`

## Using it from your own apps

Point any OpenAI-compatible client at `http://localhost:4100/v1` with a key from `.keys.json` and
model `local-model`. For a shared app, add `"user": "<person id>"` to each request.

## Notes

- The prices in `config.yaml` are made up. Pick numbers that make sense for your GPUs, e.g. cost of
  the box per month divided by tokens per month.
- Budgets need the database. Without Postgres the gateway can proxy but won't enforce limits.
- If requests fail with `Connection error`, the gateway container can't reach your model server.
  Ollama listens on `127.0.0.1` by default, which containers can't see. Run the gateway on the host
  network instead (no change to Ollama needed):

  ```bash
  docker compose down
  docker compose -f docker-compose.yml -f compose.hostnet.yml up -d
  ```
- If the gateway logs a model-not-found error, check `MODEL_NAME` (it needs the `openai/` prefix).

MIT License
