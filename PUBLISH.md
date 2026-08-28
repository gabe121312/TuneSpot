# 🎵 TuneSpot — publish guide

Free music streaming + offline listening, powered by Audius (artists who share
freely). No paywall — support comes via the ☕ coffee button (same Paddle
account as DealSpot).

## Deploy (10 min)
1. Create a NEW GitHub repo (e.g. `tunespot`) → upload ALL files from the zip.
2. Render → New + → **Web Service** → pick the repo:
   - Runtime: Python 3 · Build: `pip install -r requirements.txt`
   - Start: `python server.py` · Plan: Free
3. After deploy you get `https://tunespot-xxxx.onrender.com`.

## Environment (Render → Environment)
| Key | Value |
|-----|-------|
| `PADDLE_ENV` | `live` |
| `PADDLE_API_KEY` | same live key as DealSpot 🔒 |
| `PADDLE_CLIENT_TOKEN` | same live client token |
| `PADDLE_PRICE_COFFEE` | same `pri_…` $4 coffee price (reused!) |
| `DEALSPOT_URL` | `https://dealspot-cn44.onrender.com` (cross-promo card) |

No other setup — Audius needs no key. Music is 100% legal (creator-uploaded).

## Keep awake
cron-job.org → `https://tunespot-xxxx.onrender.com/healthz` every 10 min.

## Notes
- Downloads are stored in the user's browser (IndexedDB) — offline listening
  works with zero server involvement after download.
- The coffee checkout uses the same Paddle flow as DealSpot; tips land in the
  same payouts. No premium tier exists in TuneSpot by design.
