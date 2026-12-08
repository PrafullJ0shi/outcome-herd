"""Turn raw outcome fills into bets with known results.

Vocabulary
----------
outcome   one HIP-4 contract with two sides. Side 0 is Yes, side 1 is No.
coin      "#" + str(10 * outcome + side), the form fills use.
y         what one Yes share paid at settlement (settleFraction), 0 to 1.
q         a fill's price written as a Yes price: px for a Yes fill, 1 - px for a No fill.
d         +1 if the fill adds Yes exposure (buy Yes or sell No), -1 if it adds No exposure.

A bet is one wallet on one outcome. If a wallet trades both ways on an
outcome, its net Yes exposure decides the bet's direction; a wallet that is
mostly two-sided on that outcome (net under half its gross size) is making a
market or hedging, not forecasting, and that outcome is left out of its record.
"""
from __future__ import annotations
import json
from collections import defaultdict
from pathlib import Path

TRADE_DIRS = {"Buy", "Sell"}
TWO_SIDED_CUT = 0.5  # |net| / gross below this = not a forecast


def coin_parts(coin: str) -> tuple[int, int]:
    n = int(coin[1:])
    return n // 10, n % 10


SETTLE_TIME: dict[int, int] = {}


def _spec_time(sp: dict) -> int | None:
    """Expiry in ms UTC from a spec's time:/expiry: field, if it has one."""
    import re, calendar, time as _t
    text = sp.get("description", "") + "|" + (sp.get("question") or {}).get("description", "")
    m = re.search(r"(?:\btime|expiry):(\d{8})-(\d{4})", text)
    if not m:
        return None
    st = _t.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M")
    return calendar.timegm(st) * 1000


def load_results(raw: Path) -> tuple[dict[int, float], dict[int, dict]]:
    """Yes payoff per settled outcome, from settledOutcome replies and Settlement fills.

    Also fills SETTLE_TIME: when the result became public (Settlement fill time,
    else the expiry written in the spec).
    """
    y: dict[int, float] = {}
    spec: dict[int, dict] = {}
    for p in (raw / "fills").glob("*.json"):
        for x in json.loads(p.read_text())["fills"]:
            if x["dir"] == "Settlement":
                o, s = coin_parts(x["coin"])
                px = float(x["px"])
                y[o] = px if s == 0 else 1.0 - px
                SETTLE_TIME[o] = min(SETTLE_TIME.get(o, x["time"]), x["time"])
    for path in (raw / "settled.json", raw / "census.json"):
        if not path.exists():
            continue
        d = json.loads(path.read_text())
        d = d.get("ids", d)
        for k, r in d.items():
            if not r or "settleFraction" not in r:
                continue
            o = int(k)
            y[o] = float(r["settleFraction"])
            spec[o] = r.get("spec", {}) | ({"question": r["question"]} if "question" in r else {})
            if o not in SETTLE_TIME:
                ts = _spec_time(spec[o])
                if ts:
                    SETTLE_TIME[o] = ts
    return y, spec


def category(sp: dict | None) -> str:
    if not sp:
        return "unknown"
    name, desc = sp.get("name", ""), sp.get("description", "")
    qd = (sp.get("question") or {}).get("description", "")
    text = f"{name} {desc} {qd}"
    if "sports" in text or "participant" in text:
        return "sports"
    if "policyRate" in text or "Fed" in text:
        return "macro"
    if any(k in text for k in ("binaryPrice", "priceBinary", "priceBucket", "scalarPrice", "priceTouch", "underlying:", "perp:")):
        return "price"
    return "other"


def load_bets(raw: Path, tiers: dict[str, str] | None = None) -> list[dict]:
    y, spec = load_results(raw)
    tiers = tiers or {}
    agg: dict[tuple[str, int], dict] = defaultdict(lambda: {"fills": []})
    for p in (raw / "fills").glob("*.json"):
        d = json.loads(p.read_text())
        u = d["user"].lower()
        for x in d["fills"]:
            if x["dir"] not in TRADE_DIRS:
                continue
            o, s = coin_parts(x["coin"])
            px, sz = float(x["px"]), float(x["sz"])
            buy = x["side"] == "B"
            dd = 1 if (buy and s == 0) or (not buy and s == 1) else -1
            q = px if s == 0 else 1.0 - px
            agg[(u, o)]["fills"].append((x["time"], dd, q, sz, float(x.get("fee") or 0), bool(x.get("crossed"))))
    bets = []
    for (u, o), a in agg.items():
        if o not in y:
            continue
        f = sorted(a["fills"])
        net = sum(dd * sz for _, dd, _, sz, _, _ in f)
        gross = sum(sz for *_, sz, _, _ in [(t, dd, q, sz, fe, c) for t, dd, q, sz, fe, c in f])
        if gross <= 0 or abs(net) < TWO_SIDED_CUT * gross:
            continue
        D = 1 if net > 0 else -1
        same = [(t, q, sz, fe, c) for t, dd, q, sz, fe, c in f if dd == D]
        vol = sum(sz for _, _, sz, _, _ in same)
        q_vwap = sum(q * sz for _, q, sz, _, _ in same) / vol
        p_side = q_vwap if D == 1 else 1.0 - q_vwap
        y_side = y[o] if D == 1 else 1.0 - y[o]
        bets.append({
            "wallet": u, "outcome": o, "t": same[0][0], "t_last": f[-1][0], "dir": D,
            "p": round(p_side, 6), "y": y_side, "size": round(abs(net), 6),
            "notional": round(sum(sz * (q if D == 1 else 1 - q) for _, q, sz, _, _ in same), 4),
            "fees": round(sum(fe for *_, fe, _ in same), 6),
            "taker_share": round(sum(sz for _, _, sz, _, c in same if c) / vol, 3),
            # When the result was public. Unknown: assume a week after the last fill (conservative).
            "t_settle": SETTLE_TIME.get(o) or f[-1][0] + 7 * 86400000,
            "n_fills": len(f), "cat": category(spec.get(o)), "tier": tiers.get(u, "discovered"),
        })
    return bets
