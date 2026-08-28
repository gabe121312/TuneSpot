#!/usr/bin/env python3
"""
TuneSpot backend — free music from Audius (artists who opt in), no API key.
- Serves the PWA
- GET /api/music/trending?genre=  -> trending tracks (Audius)
- GET /api/music/search?q=         -> track search
- GET /api/music/stream/{id}       -> 302 to CDN mp3 (for <audio> playback)
- GET /api/music/proxy/{id}        -> byte-stream proxy (for offline downloads)
- GET /api/config                  -> donate link + promo settings
- GET /healthz
Music is provided by Audius' public creator-friendly API. 100% legal, no paywall.
"""
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.request import Request, urlopen
from urllib.parse import urlparse, parse_qs, quote
import json, os, time, re

PORT = int(os.environ.get("PORT", 8080))
HERE = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0",
      "Accept": "*/*"}
APP = "TuneSpot"

AUDIUS_HOSTS = ["https://api.audius.co"]
_host_i = 0
_host_ts = 0

# donation / promo (same Paddle account as DealSpot — coffee price id reused)
PADDLE_ENV = os.environ.get("PADDLE_ENV", "sandbox")
PADDLE_CLIENT_TOKEN = os.environ.get("PADDLE_CLIENT_TOKEN", "")
PADDLE_PRICE_COFFEE = os.environ.get("PADDLE_PRICE_COFFEE", "")
DEALSPOT_URL = os.environ.get("DEALSPOT_URL", "")

PADDLE_API_KEY = os.environ.get("PADDLE_API_KEY", "")
PREMIUM_SECRET = os.environ.get("PREMIUM_SECRET", "tunespot-default-secret-change-me")
import hashlib, hmac as _hmac
def _b64u(b): import base64; return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def _b64ud(s):
    import base64
    s = s.replace("-", "+").replace("_", "/"); s += "=" * (-len(s) % 4)
    return base64.b64decode(s)
def paddle_get_transaction(tid):
    base = "https://sandbox-api.paddle.com" if PADDLE_ENV == "sandbox" else "https://api.paddle.com"
    req = Request(base + "/transactions/" + quote(tid, safe="") + "?include=customer",
                  headers={"Authorization": "Bearer " + PADDLE_API_KEY, "User-Agent": "TuneSpot"})
    with urlopen(req, timeout=12) as r:
        return (json.load(r) or {}).get("data") or {}
def make_thanks_token(sid):
    body = _b64u(json.dumps({"t":"thanks","sid":hashlib.sha256(sid.encode()).hexdigest()[:12],
                             "ts":int(time.time())}, separators=(",", ":"), sort_keys=True).encode())
    sig = _b64u(_hmac.new(PREMIUM_SECRET.encode(), body.encode(), hashlib.sha256).digest())
    return body + "." + sig



def audius_host():
    global _host_i, _host_ts
    if time.time() - _host_ts > 600:
        try:
            req = Request("https://api.audius.co", headers=UA)
            with urlopen(req, timeout=8) as r:
                hosts = (json.load(r) or {}).get("data") or []
                if hosts:
                    AUDIUS_HOSTS[:] = hosts
                    _host_i = 0
        except Exception:
            pass
        _host_ts = time.time()
    return AUDIUS_HOSTS[_host_i % len(AUDIUS_HOSTS)]


def audius_get(path, params):
    q = "&".join(f"{k}={quote(str(v))}" for k, v in params.items() if v is not None)
    url = f"{audius_host()}{path}?app_name={APP}&{q}"
    req = Request(url, headers=UA)
    with urlopen(req, timeout=12) as r:
        return json.load(r).get("data") or []


def clean_track(t):
    u = t.get("user") or {}
    art = ""
    artm = t.get("artwork") or {}
    for k in ("480x480", "1000x1000", "150x150", "m"):
        if artm.get(k):
            art = artm[k]
            break
    return {
        "id": t.get("id"),
        "title": t.get("title") or "Unknown",
        "artist": u.get("name") or "Unknown artist",
        "artwork": art,
        "duration": t.get("duration") or 0,
        "plays": t.get("play_count") or 0,
        "genre": t.get("genre") or "",
    }


def stream_url(track_id):
    return f"{audius_host()}/v1/tracks/{quote(str(track_id), safe='')}/stream?app_name={APP}"


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=HERE, **k)

    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        p = urlparse(self.path)
        qs = parse_qs(p.query)
        try:
            if p.path == "/healthz":
                return self._json({"ok": True, "app": "TuneSpot"})
            if p.path == "/api/config":
                return self._json({
                    "coffee": bool(PADDLE_CLIENT_TOKEN and PADDLE_PRICE_COFFEE),
                    "paddleEnv": PADDLE_ENV,
                    "clientToken": PADDLE_CLIENT_TOKEN,
                    "coffeePrice": PADDLE_PRICE_COFFEE,
                    "dealspotUrl": DEALSPOT_URL,
                })
            if p.path == "/api/music/trending":
                genre = (qs.get("genre") or [""])[0]
                data = audius_get("/v1/tracks/trending",
                                  {"genre": genre, "limit": 30, "time": "week"})
                return self._json({"tracks": [clean_track(t) for t in data]})
            if p.path == "/api/music/search":
                q = (qs.get("q") or [""])[0].strip()
                if not q:
                    return self._json({"tracks": []})
                data = audius_get("/v1/tracks/search", {"query": q, "limit": 30})
                return self._json({"tracks": [clean_track(t) for t in data]})
            if p.path == "/api/premium/checkout-session":
                qs2 = parse_qs(p.query)
                price = PADDLE_PRICE_COFFEE
                if not PADDLE_API_KEY or not price:
                    return self._json({"ok": False, "error": "Support not configured yet"}, 503)
                body = json.dumps({"items": [{"price_id": price, "quantity": 1}]}).encode()
                base = "https://sandbox-api.paddle.com" if PADDLE_ENV == "sandbox" else "https://api.paddle.com"
                req = Request(base + "/transactions", data=body, method="POST",
                              headers={"Authorization": "Bearer " + PADDLE_API_KEY,
                                       "Content-Type": "application/json", "User-Agent": "TuneSpot"})
                try:
                    with urlopen(req, timeout=12) as r:
                        data = (json.load(r) or {}).get("data") or {}
                except Exception as e:
                    return self._json({"ok": False, "error": "Could not start checkout — try again"}, 502)
                txn = data.get("id") or ""
                if not txn.startswith("txn_"):
                    return self._json({"ok": False, "error": "Unexpected response"}, 502)
                return self._json({"ok": True, "txn": txn})
            m = re.fullmatch(r"/api/music/stream/([A-Za-z0-9]+)", p.path)
            if m:
                req = Request(stream_url(m.group(1)), headers=UA)
                try:
                    urlopen(req, timeout=10)  # resolve redirect
                except Exception as e:
                    final = getattr(e, "url", None)
                    if not final:
                        return self._json({"error": "stream unavailable"}, 502)
                else:
                    final = req.full_url
                self.send_response(302)
                self.send_header("Location", final)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            m = re.fullmatch(r"/api/music/proxy/([A-Za-z0-9]+)", p.path)
            if m:
                req = Request(stream_url(m.group(1)), headers=UA)
                with urlopen(req, timeout=20) as up:
                    self.send_response(200)
                    self.send_header("Content-Type",
                                     up.headers.get("Content-Type", "audio/mpeg"))
                    self.send_header("Access-Control-Allow-Origin", "*")
                    cl = up.headers.get("Content-Length")
                    if cl:
                        self.send_header("Content-Length", cl)
                    self.end_headers()
                    while True:
                        chunk = up.read(65536)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                return
        except Exception as e:
            return self._json({"error": str(e)}, 502)
        return super().do_GET()


if __name__ == "__main__":
    print(f"TuneSpot running on http://0.0.0.0:{PORT}")
    HTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
