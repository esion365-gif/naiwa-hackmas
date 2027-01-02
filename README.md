# Naiwa Freebie Butler（奶蛙薅羊毛管家）

Fly.io Hack-mas entry (Dec 26, 2026 – Jan 1, 2027). A personal agent that lives
on a Fly.io Sprite and guards every free credit, trial, point and quota you
own so none of them expire unused — while wearing the ugliest Christmas
sweater legally allowed.

## Live demo

**Backup demo (current): https://concord-operating-log-registry.trycloudflare.com**

The original Sprite demo (naiwa-hackmas-cal5z.sprites.app) went offline when the
Fly.io welcome credit ran out, so the same app now runs on a free backup server.
Note: this is a temporary tunnel URL and may change if the server restarts.

## What it does
- **Freebie ledger** seeded with real accounts: expiring carrier points,
  cloud trial VMs/credits, GPU quotas, price watches — each with amount,
  expiry date, status (active / locked / pending) and a next action.
- **Urgency ranking**: sooner expiry + higher value + actually-usable wins.
  Locked/pending items are down-ranked and never presented as usable.
- **Butler's Orders**: one clear "use this first" list. Advice is enriched
  through a **Sprites connector** (managed OpenRouter) via the gateway —
  the Sprite only knows the gateway URL, the API key never enters it.
  If the connector is unreachable, a local rule engine answers instead.
- Add/remove ledger items from the UI; state persists on the Sprite's disk.

## Run
```
PORT=8080 CONNECTOR_GATEWAY_URL=<gateway base url> python3 app.py
```
No dependencies beyond Python 3 stdlib. On a Sprite, register the `http`
service on port 8080 and make the URL public for the demo.

## Why the sweater
Grand Prize $2,500 for the best agent; Ugliest Sweater $1,000 for the most
gloriously tacky. Naiwa intends to collect both. 🍮
