#!/usr/bin/env bash
# Checks everything the demo needs before you start it.
set -u
cd "$(dirname "$0")/.."
ok=0; bad=0
pass() { echo "  PASS  $1"; ok=$((ok+1)); }
fail() { echo "  FAIL  $1"; [ -n "${2:-}" ] && echo "        fix: $2"; bad=$((bad+1)); }

[ -f .env ] || { echo "No .env. Run: cp .env.example .env"; exit 1; }
set -a; . ./.env; set +a
MODELS_URL="${MODEL_SERVER_CHECK_URL:-http://127.0.0.1:11434/v1/models}"

echo "== Preflight"
command -v docker >/dev/null && docker info >/dev/null 2>&1 && pass "docker running" \
  || fail "docker running" "start docker, or add your user to the docker group"
docker compose version >/dev/null 2>&1 && pass "docker compose plugin" || fail "docker compose plugin"
command -v python3 >/dev/null && pass "python3 $(python3 -c 'import sys;print(sys.version.split()[0])')" \
  || fail "python3"

case "${LITELLM_MASTER_KEY:-}" in sk-change-me|"") fail "master key set in .env" "see step 2 of the README";;
  sk-*) pass "master key set in .env";; *) fail "master key starts with sk-";; esac

ids=$(curl -s -m 5 "$MODELS_URL" | python3 -c "import sys,json;print('\n'.join(m['id'] for m in json.load(sys.stdin)['data']))" 2>/dev/null)
if [ -z "$ids" ]; then
  fail "model server answers at $MODELS_URL" "start Ollama/vLLM, or set MODEL_SERVER_CHECK_URL in .env"
else
  pass "model server answers at $MODELS_URL"
  for var in FAST_MODEL SMART_MODEL; do
    id="${!var#openai/}"
    echo "$ids" | grep -qx "$id" && pass "$var = $id is available" \
      || fail "$var = $id is available" "ollama pull $id   (or change $var in .env)"
  done
fi

for p in "${GATEWAY_PORT:-4100}" "${DB_PORT:-5433}"; do
  if ss -ltn 2>/dev/null | grep -q ":$p "; then
    docker compose -f docker-compose.yml -f compose.hostnet.yml ps 2>/dev/null | grep -q llm-budgets \
      && pass "port $p (used by this demo)" || fail "port $p is free" "set another port in .env"
  else pass "port $p is free"; fi
done

echo; echo "$ok passed, $bad failed"
[ "$bad" -eq 0 ]
