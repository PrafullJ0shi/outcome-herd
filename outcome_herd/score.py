"""Score wallets as forecasters against settled results.

Every formula here is explained in plain words in METHOD.md.
"""
from __future__ import annotations
import math
from collections import defaultdict

EPS = 0.005  # forecasts are clipped to [EPS, 1 - EPS] before log loss


def clip(x: float) -> float:
    return min(1 - EPS, max(EPS, x))


def brier(f: float, y: float) -> float:
    return (f - y) ** 2


def logloss(f: float, y: float) -> float:
    f = clip(f)
    return -(y * math.log(f) + (1 - y) * math.log(1 - f))


def calibration_bins(bets: list[dict], k: int = 10) -> list[dict]:
    """Group bets by the price paid for the side taken; compare the share that won with the price."""
    b = defaultdict(list)
    for x in bets:
        b[min(k - 1, int(x["p"] * k))].append(x)
    out = []
    for i in range(k):
        xs = b.get(i, [])
        n = len(xs)
        if not n:
            out.append({"lo": i / k, "hi": (i + 1) / k, "n": 0})
            continue
        mp = sum(x["p"] for x in xs) / n
        wr = sum(x["y"] for x in xs) / n
        se = math.sqrt(max(wr * (1 - wr), 1e-9) / n)
        out.append({"lo": i / k, "hi": (i + 1) / k, "n": n, "mean_price": mp, "win_rate": wr,
                    "lo95": max(0.0, wr - 1.96 * se), "hi95": min(1.0, wr + 1.96 * se)})
    return out


def wallet_raw(bets: list[dict]) -> dict[str, dict]:
    """Per wallet: number of bets, mean edge per contract and its null variance."""
    by = defaultdict(list)
    for x in bets:
        by[x["wallet"]].append(x)
    out = {}
    for w, xs in by.items():
        n = len(xs)
        e = [x["y"] - x["p"] for x in xs]
        var0 = sum(x["p"] * (1 - x["p"]) for x in xs) / n  # variance of y - p if the price is right
        out[w] = {"n": n, "edge": sum(e) / n, "var0": max(var0, 1e-4), "bets": xs}
    return out


def tau2(raw: dict[str, dict], n_min: int) -> float:
    """Spread of true skill across wallets, by method of moments (never below zero)."""
    xs = [r for r in raw.values() if r["n"] >= n_min]
    if len(xs) < 3:
        return 0.0
    m = sum(r["edge"] for r in xs) / len(xs)
    total = sum((r["edge"] - m) ** 2 for r in xs) / (len(xs) - 1)
    noise = sum(r["var0"] / r["n"] for r in xs) / len(xs)
    return max(0.0, total - noise)


def shrink(edge: float, var0: float, n: int, t2: float) -> float:
    """Pull a wallet's mean edge toward zero (the market) by how noisy its record is."""
    if n <= 0 or t2 <= 0:
        return 0.0
    return edge * t2 / (t2 + var0 / n)


def score_wallets(bets: list[dict], n_min: int = 30) -> tuple[list[dict], float]:
    raw = wallet_raw(bets)
    t2 = tau2(raw, n_min)
    rows = []
    for w, r in raw.items():
        n, xs = r["n"], r["bets"]
        s = shrink(r["edge"], r["var0"], n, t2)
        se = math.sqrt(r["var0"] / n)
        # Leave-one-out: each bet is forecast with the wallet's shrunk edge from its other bets.
        tot = sum(x["y"] - x["p"] for x in xs)
        bm = bw = lm = lw = 0.0
        for x in xs:
            if n > 1:
                e_loo = shrink((tot - (x["y"] - x["p"])) / (n - 1), r["var0"], n - 1, t2)
            else:
                e_loo = 0.0
            f = clip(x["p"] + e_loo)
            bm += brier(x["p"], x["y"]); bw += brier(f, x["y"])
            lm += logloss(x["p"], x["y"]); lw += logloss(f, x["y"])
        pnl = sum(x["size"] * (x["y"] - x["p"]) - x["fees"] for x in xs)
        notional = sum(x["notional"] for x in xs)
        rows.append({
            "wallet": w, "tier": xs[0]["tier"], "n": n, "edge": r["edge"], "se": se,
            "z": r["edge"] / se, "shrunk": s, "eligible": n >= n_min,
            "brier_market": bm / n, "brier_wallet": bw / n,
            "bss": 1 - (bw / bm) if bm > 0 else 0.0,
            "logloss_market": lm / n, "logloss_wallet": lw / n,
            "pnl": pnl, "notional": notional, "roi": pnl / notional if notional else 0.0,
            "win_rate": sum(x["y"] for x in xs) / n, "mean_price": sum(x["p"] for x in xs) / n,
            "taker_share": sum(x["taker_share"] for x in xs) / n,
        })
    rows.sort(key=lambda r: -r["shrunk"])
    return rows, t2
