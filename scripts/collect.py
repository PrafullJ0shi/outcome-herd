"""Read-only collector for HIP-4 outcome data from the public Hyperliquid info API.

It never signs or sends an order. Every request is a POST to /info.
Requests are cached on disk, so the script can be stopped and restarted.
A token bucket keeps it inside a small slice of the public 1,200 weight/min cap.
"""
import hashlib, json, os, sys, time, random, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests

API = "https://api.hyperliquid.xyz/info"
RAW = Path(os.environ.get("OH_RAW", "raw"))
BUDGET = float(os.environ.get("OH_BUDGET", "360"))  # weight per minute
START_MS = 1777593600000  # 2026-05-01 00:00 UTC, the day before HIP-4 went live
ITEM_WEIGHTED = {"recentTrades", "userFills", "userFillsByTime"}

_tokens, _last = BUDGET, time.time()


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)
S = requests.Session()


_lock = threading.Lock()


def _spend(w):
    global _tokens, _last
    while True:
        with _lock:
            now = time.time()
            _tokens = min(BUDGET, _tokens + (now - _last) * BUDGET / 60)
            _last = now
            if _tokens >= w:
                _tokens -= w
                return
            wait = (w - _tokens) * 60 / BUDGET + 0.05
        time.sleep(wait)


def info(body, cache=True):
    key = hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest()
    p = RAW / "cache" / key[:2] / (key + ".json")
    if cache and p.exists():
        return json.loads(p.read_text())
    base = 2 if body["type"] in ("spotClearinghouseState", "clearinghouseState") else 20
    _spend(base)
    for attempt in range(8):
        try:
            r = S.post(API, json=body, timeout=30)
            if r.status_code >= 500 and attempt >= 1:
                log("give up", body.get("coin") or body.get("user") or body.get("outcome"), r.status_code)
                out = None
                break
            if r.status_code == 429:
                log("429", body["type"]); time.sleep(20 * (attempt + 1)); continue
            r.raise_for_status()
            out = r.json()
            break
        except Exception as e:  # network blip
            log("retry", body["type"], type(e).__name__, str(e)[:80])
            time.sleep(5 * (attempt + 1))
    else:
        return None
    if body["type"] in ITEM_WEIGHTED and isinstance(out, list):
        _spend(len(out) / 20)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out))
    return out




def phase_discover():
    meta = info({"type": "outcomeMeta"}, cache=False)
    (RAW / "outcomeMeta.json").write_text(json.dumps(meta))
    users = {}
    # Yes side of every live outcome; each trade lists both wallets, so the No book adds few new names.
    coins = [f"#{10*o['outcome']}" for o in meta["outcomes"]]
    for i, c in enumerate(coins):
        tr = info({"type": "recentTrades", "coin": c}) or []
        for t in tr:
            for u in t.get("users", []):
                users[u.lower()] = users.get(u.lower(), 0) + 1
        if i % 50 == 0:
            log("discover", i, len(coins), "users", len(users))
    (RAW / "discovered.json").write_text(json.dumps(users))
    return users


def phase_screen(tiers):
    """Which herd wallets hold outcome shares? Verified tier first, then good. 6 threads, shared budget."""
    holders = {}
    path = RAW / "cohort_holders.json"
    order = sorted(tiers, key=lambda a: (tiers[a] != "verified", a))
    done = [0]

    def one(a):
        st = info({"type": "spotClearinghouseState", "user": a}) or {}
        n = sum(1 for b in st.get("balances", []) if b["coin"].startswith("+"))
        if n:
            holders[a] = n
        done[0] += 1
        if done[0] % 500 == 0:
            log("screen", done[0], len(order), "holders", len(holders))
            path.write_text(json.dumps(holders))

    with ThreadPoolExecutor(6) as ex:
        list(ex.map(one, order))
    path.write_text(json.dumps(holders))
    return holders


def fills_for(user, max_pages):
    """Most recent fills first (userFills), then older pages (userFillsByTime), outcome fills only.

    The public API only serves a wallet's 10,000 most recent fills, so very
    active wallets only show their latest days. That limit is reported.
    """
    f = info({"type": "userFills", "user": user, "aggregateByTime": True}) or []
    out, pages = [x for x in f if x["coin"].startswith("#")], 1
    while pages < max_pages and len(f) >= 2000:
        end = min(x["time"] for x in f) - 1
        f = info({"type": "userFillsByTime", "user": user, "startTime": START_MS, "endTime": end, "aggregateByTime": True}) or []
        pages += 1
        out += [x for x in f if x["coin"].startswith("#") and x["time"] <= end]
    return out, pages


def phase_fills(users, tag, max_pages):
    d = RAW / "fills"; d.mkdir(parents=True, exist_ok=True)
    for i, u in enumerate(users):
        p = d / f"{u}.json"
        if p.exists():
            continue
        f, pages = fills_for(u, max_pages)
        p.write_text(json.dumps({"user": u, "src": tag, "pages": pages, "capped": pages >= max_pages, "fills": f}))
        if i % 20 == 0:
            log("fills", tag, i, len(users), u[:8], len(f))


def phase_settled(cap=int(os.environ.get("OH_SETTLED_CAP", "1200"))):
    """settledOutcome for traded outcomes whose result is not already in a Settlement fill.

    Ordered by how many sample wallets traded the outcome, capped to stay polite.
    """
    known, wallets = {}, {}
    for p in (RAW / "fills").glob("*.json"):
        d = json.loads(p.read_text())
        for x in d["fills"]:
            o = int(x["coin"][1:]) // 10
            wallets.setdefault(o, set()).add(d["user"])
            if x["dir"] == "Settlement":
                known[o] = 1
    live = {o["outcome"] for o in json.loads((RAW / "outcomeMeta.json").read_text())["outcomes"]}
    todo = sorted((o for o in wallets if o not in live and o not in known), key=lambda o: -len(wallets[o]))[:cap]
    log("settled todo", len(todo), "of", len(wallets), "traded; known from fills", len(known))
    path = RAW / "settled.json"
    res = json.loads(path.read_text()) if path.exists() else {}
    def one(o):
        if str(o) in res:
            return
        r = info({"type": "settledOutcome", "outcome": o})
        if r:
            res[str(o)] = r
        if len(res) % 200 == 0:
            log("settled", len(res), len(todo))
            path.write_text(json.dumps(res))

    with ThreadPoolExecutor(6) as ex:
        list(ex.map(one, todo))
    path.write_text(json.dumps(res))


def phase_census(n=300, seed=7):
    """Random sample of outcome ids, to describe the whole universe without fetching all of it."""
    meta = json.loads((RAW / "outcomeMeta.json").read_text())
    hi = max(o["outcome"] for o in meta["outcomes"])
    rng = random.Random(seed)
    ids = sorted(rng.sample(range(0, hi + 1), n))
    res = {}
    for i, o in enumerate(ids):
        r = info({"type": "settledOutcome", "outcome": o})
        res[o] = r
        if i % 100 == 0:
            log("census", i, n)
    (RAW / "census.json").write_text(json.dumps({"max_id": hi, "seed": seed, "ids": res}))


if __name__ == "__main__":
    step = sys.argv[1]
    tiers = json.loads(Path(os.environ.get("OH_TIERS", "tiers.json")).read_text())
    if step == "discover":
        phase_discover()
    elif step == "discover_fills":
        u = json.loads((RAW / "discovered.json").read_text())
        phase_fills(sorted(u, key=lambda a: -u[a]), "discovered", 2)
    elif step == "screen":
        phase_screen(tiers)
    elif step == "cohort_fills":
        h = json.loads((RAW / "cohort_holders.json").read_text())
        phase_fills(sorted(h, key=lambda a: -h[a]), "cohort", 2)
    elif step == "settled":
        phase_settled()
    elif step == "census":
        phase_census()
    elif step == "all":
        for s in ("discover", "discover_fills", "screen", "cohort_fills", "census", "settled"):
            os.system(f"{sys.executable} {__file__} {s}")
