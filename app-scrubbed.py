#!/usr/bin/env python3
"""Naiwa Freebie Butler - Fly.io Hack-mas entry.

A personal agent that lives on a Sprite and guards every free credit,
trial and point you own so none of them expire unused. It wears the
ugliest Christmas sweater on the internet while doing it.

Connector: advice can be enriched through a Sprites connector gateway
(e.g. managed OpenRouter). The Sprite only knows the gateway URL from
the CONNECTOR_GATEWAY_URL env var; the API key never enters the Sprite.
Without a gateway configured, a local rule engine answers instead.
"""
import json
import os
import urllib.request
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).parent
LEDGER_FILE = ROOT / "ledger.json"
PORT = int(os.environ.get("PORT", "8080"))
GATEWAY = os.environ.get("CONNECTOR_GATEWAY_URL", "").rstrip("/")
MODEL = os.environ.get("CONNECTOR_MODEL", "openai/gpt-oss-20b:free")


def load_ledger():
    if LEDGER_FILE.exists():
        return json.loads(LEDGER_FILE.read_text(encoding="utf-8"))
    seed = json.loads((ROOT / "seed.json").read_text(encoding="utf-8"))
    save_ledger(seed)
    return seed


def save_ledger(items):
    LEDGER_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def enrich(items):
    today = date.today()
    out = []
    for it in items:
        it = dict(it)
        exp = it.get("expires")
        days = None
        if exp:
            days = (date.fromisoformat(exp) - today).days
        it["days_left"] = days
        # Urgency score: sooner expiry + higher value + ready-to-use wins.
        value = float(it.get("value_score", 5))
        if days is None:
            urgency = value * 0.5
        elif days < 0:
            urgency = -1
        else:
            urgency = value * 100.0 / (days + 2)
        if it.get("status") in ("locked", "pending"):
            urgency *= 0.35  # can't spend what you haven't unlocked yet
        it["urgency"] = round(urgency, 2)
        out.append(it)
    out.sort(key=lambda x: -x["urgency"])
    return out


def local_advice(items):
    ranked = enrich(items)
    usable = [i for i in ranked if i.get("status") == "active" and (i["days_left"] is None or i["days_left"] >= 0)]
    lines = []
    if usable:
        top = usable[0]
        when = f"only {top['days_left']} day(s) left" if top["days_left"] is not None else "no expiry pressure"
        lines.append(f"USE FIRST: {top['name']} ({top['amount']}) - {when}. {top.get('action','')}")
        for it in usable[1:4]:
            d = f"{it['days_left']}d left" if it["days_left"] is not None else "no deadline"
            lines.append(f"Then: {it['name']} ({it['amount']}, {d}). {it.get('action','')}")
    locked = [i for i in ranked if i.get("status") in ("locked", "pending")]
    for it in locked:
        lines.append(f"NOT YET USABLE: {it['name']} is {it['status']} - {it.get('action','')}")
    expired = [i for i in ranked if i["days_left"] is not None and i["days_left"] < 0]
    for it in expired:
        lines.append(f"EXPIRED: {it['name']} slipped away. Naiwa mourns for 3 seconds, then moves on.")
    return "\n".join(lines) or "Ledger is empty. Go claim something free!"


def connector_advice(items):
    """Ask an LLM through the Sprites connector gateway. Key stays off-Sprite."""
    if not GATEWAY:
        return None
    prompt = (
        "You are Naiwa, a milk-yellow frog butler in a gloriously ugly Christmas sweater. "
        "Below is my free-credit ledger as JSON. In under 120 words, tell me what to use "
        "first and why, flag anything expiring within 14 days, and never claim locked or "
        "pending items are usable. Be funny but precise.\n\n"
        + json.dumps(enrich(items), ensure_ascii=False)
    )
    body = json.dumps({
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 300,
    }).encode()
    req = urllib.request.Request(
        GATEWAY + "/v1/chat/completions",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode())
    return data["choices"][0]["message"]["content"]


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        raw = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, (ROOT / "index.html").read_text(encoding="utf-8"), "text/html; charset=utf-8")
        elif self.path == "/api/ledger":
            self._send(200, json.dumps(enrich(load_ledger()), ensure_ascii=False))
        elif self.path == "/api/advice":
            items = load_ledger()
            source, text = "local-rules", None
            try:
                text = connector_advice(items)
                if text:
                    source = "sprites-connector"
            except Exception as e:  # gateway down -> butler still butlers
                text = None
                source = f"local-rules (connector error: {type(e).__name__})"
            if not text:
                text = local_advice(items)
            self._send(200, json.dumps({"source": source, "advice": text,
                                        "generated_at": datetime.now().isoformat(timespec="seconds")},
                                       ensure_ascii=False))
        elif self.path == "/api/connector":
            # Sprites GitHub connector: gateway attaches OAuth token off-Sprite.
            try:
                req = urllib.request.Request(GATEWAY + "/repos/esion365-gif/naiwa-hackmas", headers={"Accept": "application/json"})
                with urllib.request.urlopen(req, timeout=15) as resp:
                    repo = json.loads(resp.read().decode())
                self._send(200, json.dumps({"connector": "github", "repo": repo.get("full_name"), "stars": repo.get("stargazers_count"), "updated_at": repo.get("updated_at")}, ensure_ascii=False))
            except Exception as e:
                self._send(200, json.dumps({"connector": "github", "error": type(e).__name__}, ensure_ascii=False))
        elif self.path == "/healthz":
            self._send(200, json.dumps({"ok": True, "connector_configured": bool(GATEWAY), "connector": "github"}))
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self._send(400, json.dumps({"error": "bad json"}))
        items = load_ledger()
        if self.path == "/api/ledger/add":
            required = ("name", "amount")
            if not all(payload.get(k) for k in required):
                return self._send(400, json.dumps({"error": "name and amount required"}))
            items.append({
                "name": str(payload["name"])[:80],
                "amount": str(payload["amount"])[:80],
                "expires": payload.get("expires") or None,
                "status": payload.get("status", "active"),
                "value_score": float(payload.get("value_score", 5)),
                "action": str(payload.get("action", ""))[:200],
            })
            save_ledger(items)
            self._send(200, json.dumps(enrich(items), ensure_ascii=False))
        elif self.path == "/api/ledger/delete":
            name = payload.get("name")
            items = [i for i in items if i["name"] != name]
            save_ledger(items)
            self._send(200, json.dumps(enrich(items), ensure_ascii=False))
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"Naiwa Freebie Butler on :{PORT} (connector={'yes' if GATEWAY else 'local-rules'})")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
