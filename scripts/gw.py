"""Tiny stdlib client for the gateway API."""
import json
import os
import time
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


class Resp:
    def __init__(self, status, body, headers, ms):
        self.status, self.body, self.headers, self.ms = status, body, headers, ms

    @property
    def ok(self):
        return self.status < 300

    @property
    def text(self):
        return json.dumps(self.body)

    def header(self, name):
        for k, v in self.headers.items():
            if k.lower() == name.lower():
                return v
        return None


def call(method, path, body=None, key=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={
        "Authorization": f"Bearer {key or MASTER}", "Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            raw, status, headers = r.read(), r.status, dict(r.headers)
    except urllib.error.HTTPError as e:
        raw, status, headers = e.read(), e.code, dict(e.headers)
    ms = int((time.time() - t0) * 1000)
    try:
        body = json.loads(raw or b"{}")
    except ValueError:
        body = {"raw": raw.decode(errors="replace")}
    return Resp(status, body, headers, ms)


def chat(key, model, prompt, user=None, max_tokens=120):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens}
    if user:
        body["user"] = user          # who is really asking, when many people share one key
    return call("POST", "/v1/chat/completions", body, key=key)


def is_budget_block(r):
    return not r.ok and "budget" in r.text.lower()


def is_model_denied(r):
    t = r.text.lower()
    return not r.ok and ("invalid model" in t or "not allowed" in t or "model access" in t)


def short_error(r, n=140):
    err = r.body.get("error") if isinstance(r.body, dict) else None
    msg = err.get("message") if isinstance(err, dict) else None
    return (msg or r.text)[:n].replace("\n", " ")
