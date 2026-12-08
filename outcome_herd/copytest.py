"""Blind walk-forward copy test against the market price.

At the start of each fold the rule only sees bets whose results were public
before that moment. It picks wallets, then copies their new bets during the
fold at the wallet's own price plus a cost. Nothing from the fold is used to
pick the wallets. See PREREGISTRATION.md for the locked rule.
"""
from __future__ import annotations
import math, random
from collections import defaultdict
from .score import score_wallets, clip, brier, logloss

DAY = 86400000


def pick(train: list[dict], rule: dict) -> dict[str, float]:
    rows, _ = score_wallets(train, rule["n_min"])
    ok = [r for r in rows if r["eligible"] and r["shrunk"] > rule["min_shrunk"]]
    return {r["wallet"]: r["shrunk"] for r in ok[: rule["top_k"]]}


def copies_for(bets: list[dict], picks: dict[str, float], lo: int, hi: int) -> list[dict]:
    """One copy per outcome: the earliest picked bet; skip outcomes where picks disagree."""
    by = defaultdict(list)
    for b in bets:
        if b["wallet"] in picks and lo <= b["t"] < hi:
            by[b["outcome"]].append(b)
    out = []
    for o, xs in by.items():
        if len({x["dir"] for x in xs}) > 1:
            continue
        x = min(xs, key=lambda b: b["t"])
        out.append(x | {"shrunk": picks[x["wallet"]]})
    return out


def evaluate(copies: list[dict], cost: float) -> dict:
    n = len(copies)
    if not n:
        return {"n": 0}
    edges = [c["y"] - min(0.999, c["p"] + cost) for c in copies]
    paid = sum(min(0.999, c["p"] + cost) for c in copies)
    bm = sum(brier(c["p"], c["y"]) for c in copies) / n
    bf = sum(brier(clip(c["p"] + c["shrunk"]), c["y"]) for c in copies) / n
    lm = sum(logloss(c["p"], c["y"]) for c in copies) / n
    lf = sum(logloss(clip(c["p"] + c["shrunk"]), c["y"]) for c in copies) / n
    return {"n": n, "mean_edge": sum(edges) / n, "roi": sum(edges) / paid,
            "hit_rate": sum(c["y"] for c in copies) / n, "mean_price": sum(c["p"] for c in copies) / n,
            "brier_market": bm, "brier_follow": bf, "bss": 1 - bf / bm if bm else 0.0,
            "logloss_market": lm, "logloss_follow": lf}


def bootstrap_ci(copies: list[dict], cost: float, reps: int = 2000, seed: int = 11) -> tuple[float, float]:
    """95% interval for the mean edge per copy, resampling whole outcomes.

    Bets on the same outcome share one result, so they are not independent.
    Resampling outcomes (clusters) keeps that in the interval.
    """
    if len(copies) < 2:
        return (float("nan"), float("nan"))
    rng = random.Random(seed)
    groups = defaultdict(list)
    for c in copies:
        groups[c["outcome"]].append(c["y"] - min(0.999, c["p"] + cost))
    g = [(sum(v), len(v)) for v in groups.values()]
    m = len(g)
    ms = []
    for _ in range(reps):
        s = k = 0
        for _ in range(m):
            a, b = g[rng.randrange(m)]
            s += a; k += b
        ms.append(s / k)
    ms.sort()
    return ms[int(0.025 * reps)], ms[int(0.975 * reps) - 1]


def walk_forward(bets: list[dict], rule: dict, start: int, end: int) -> dict:
    fold = rule["fold_days"] * DAY
    folds, all_copies, placebo_pool = [], [], []
    t = start
    while t < end:
        hi = min(t + fold, end)
        train = [b for b in bets if b["t_settle"] < t and b["t"] < t]
        picks = pick(train, rule)
        cps = copies_for(bets, picks, t, hi)
        rows, _ = score_wallets(train, rule["n_min"])
        eligible = [r["wallet"] for r in rows if r["eligible"]]
        placebo_pool.append((t, hi, eligible, len(picks)))
        folds.append({"start": t, "end": hi, "train_bets": len(train), "eligible": len(eligible),
                      "picked": len(picks), "copies": len(cps), "result": evaluate(cps, rule["cost"])})
        all_copies += cps
        t = hi
    res = evaluate(all_copies, rule["cost"])
    res["ci95"] = bootstrap_ci(all_copies, rule["cost"])
    res["sensitivity"] = {str(c): evaluate(all_copies, c).get("mean_edge") for c in rule["cost_grid"]}
    # Placebo: same number of wallets per fold, drawn at random from the eligible pool.
    rng = random.Random(rule["seed"])
    plac = []
    for _ in range(rule["placebo_draws"]):
        cps = []
        for lo, hi, el, k in placebo_pool:
            if not el:
                continue
            ws = rng.sample(el, min(len(el), max(k, 1) if k else min(rule["top_k"], len(el))))
            cps += copies_for(bets, {w: 0.0 for w in ws}, lo, hi)
        if cps:
            plac.append(evaluate(cps, rule["cost"])["mean_edge"])
    plac.sort()
    res["placebo"] = {"draws": len(plac), "median": plac[len(plac) // 2] if plac else None,
                      "p95": plac[int(0.95 * len(plac)) - 1] if plac else None,
                      "share_beaten": (sum(1 for p in plac if p < res.get("mean_edge", 0)) / len(plac)) if plac else None}
    # Market baseline: every test-period bet by every wallet, copied the same way.
    everyone = [b | {"shrunk": 0.0} for b in bets if start <= b["t"] < end]
    res["everyone"] = evaluate(everyone, rule["cost"])
    res["everyone"]["ci95"] = bootstrap_ci(everyone, rule["cost"])
    return {"folds": folds, "overall": res, "copies": all_copies}
