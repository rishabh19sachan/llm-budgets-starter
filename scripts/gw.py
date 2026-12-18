"""Tiny stdlib client for the gateway admin API."""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_env():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


load_env()
BASE = os.getenv("GATEWAY_URL", f"http://localhost:{os.getenv('GATEWAY_PORT', '4100')}")
MASTER = os.getenv("LITELLM_MASTER_KEY", "")
KEYS_FILE = ROOT / ".keys.json"


def call(method, path, body=None, key=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={
        "Authorization": f"Bearer {key or MASTER}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raw = e.read().decode(errors="replace")
        try:
            return e.code, json.loads(raw)
        except ValueError:
            return e.code, {"raw": raw}


def chat(key, prompt, user=None):
    body = {"model": "local-model", "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 120}
    if user:
        body["user"] = user          # who is really asking, when many people share one key
    return call("POST", "/v1/chat/completions", body, key=key)


def is_budget_block(status, body):
    return status in (400, 401, 422, 429) and "budget" in json.dumps(body).lower()
