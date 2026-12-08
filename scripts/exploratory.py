"""Exploratory checks run AFTER the locked test. Not preregistered; they cannot change the verdict.
They ask only how fragile the locked result is."""
import calendar, gzip, json, sys, time
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from outcome_herd.copytest import walk_forward, evaluate, bootstrap_ci

ROOT = Path(__file__).resolve().parents[1]
rule = json.loads((ROOT / "prereg.json").read_text())
ms = lambda s: calendar.timegm(time.strptime(s, "%Y-%m-%dT%H:%M:%SZ")) * 1000
snap = json.loads(gzip.open(ROOT / "data" / "snapshot.json.gz", "rt").read())
bets = snap["bets"]
start, end = ms(rule["test_start_utc"]), ms(rule["test_end_utc"])
base = walk_forward(bets, rule, start, end)
cp = base["copies"]
out = {"note": "Exploratory, run after the locked test. Not preregistered."}


def summ(c):
    e = evaluate(c, rule["cost"])
    return {"n": e["n"], "mean_edge": e["mean_edge"], "ci95": bootstrap_ci(c, rule["cost"]), "hit_rate": e["hit_rate"], "mean_price": e["mean_price"]}


top = Counter(c["wallet"] for c in cp).most_common(1)[0][0]
out["top_wallet"] = top
out["top_wallet_share_of_copies"] = sum(1 for c in cp if c["wallet"] == top) / len(cp)
out["locked"] = summ(cp)
out["copies_without_top_wallet"] = summ([c for c in cp if c["wallet"] != top])
rerun = walk_forward([b for b in bets if b["wallet"] != top], rule, start, end)
out["rerun_without_top_wallet"] = summ(rerun["copies"])
out["rerun_without_top_wallet"]["placebo"] = rerun["overall"]["placebo"]
by_wallet = {}
for w in {c["wallet"] for c in cp}:
    s = [c for c in cp if c["wallet"] == w]
    by_wallet[w] = {"n": len(s), "mean_edge": evaluate(s, rule["cost"])["mean_edge"]}
out["by_wallet"] = dict(sorted(by_wallet.items(), key=lambda kv: -kv[1]["n"]))
out["wallets_with_positive_edge"] = sum(1 for v in by_wallet.values() if v["mean_edge"] > 0)
out["wallets_copied"] = len(by_wallet)
bins = {}
for lo, hi in ((0, .2), (.2, .5), (.5, .8), (.8, 1.01)):
    s = [c for c in cp if lo <= c["p"] < hi]
    bins[f"{lo:.1f}-{min(hi,1):.1f}"] = summ(s) if len(s) > 1 else {"n": len(s)}
out["by_price_band"] = bins
out["by_tier"] = {t: summ([c for c in cp if c["tier"] == t]) for t in {c["tier"] for c in cp} if sum(1 for c in cp if c["tier"] == t) > 1}
from outcome_herd.score import score_wallets
rows, _ = score_wallets(bets, rule["n_min"])
ts = {}
for t in ("verified", "good", "discovered"):
    xs = [r for r in rows if r["tier"] == t and r["eligible"]]
    ed = sorted(r["edge"] for r in xs)
    ts[t] = {"eligible_wallets": len(xs), "edge_above_zero": sum(1 for r in xs if r["edge"] > 0),
             "z_above_2": sum(1 for r in xs if r["z"] > 2), "median_edge": ed[len(ed) // 2] if ed else None,
             "all_wallets_with_bets": sum(1 for r in rows if r["tier"] == t)}
out["tier_summary_all_history"] = ts
# simple per-outcome-clustering: share of copies on 5-minute / daily crypto binaries is unknown (spec not frozen), so not reported.
(ROOT / "exploratory.json").write_text(json.dumps(out, indent=1, default=str))
print(json.dumps({k: v for k, v in out.items() if k not in ("by_wallet",)}, indent=1, default=str)[:3500])
