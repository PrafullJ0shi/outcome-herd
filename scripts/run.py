"""Run the preregistered test and write results.json.

Refuses to run if prereg.json does not hash to the value in PREREGISTRATION.sha256.
Usage: python3 scripts/run.py RAW_DIR TIERS_JSON
"""
import calendar, hashlib, json, sys, time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from outcome_herd.data import load_bets, load_results, category
from outcome_herd.score import score_wallets, calibration_bins, brier
from outcome_herd.copytest import walk_forward

ROOT = Path(__file__).resolve().parents[1]
raw, tiers_path = Path(sys.argv[1]), Path(sys.argv[2])

want = (ROOT / "PREREGISTRATION.sha256").read_text().split()[0]
have = hashlib.sha256((ROOT / "prereg.json").read_bytes()).hexdigest()
if want != have:
    sys.exit(f"prereg.json changed after it was locked ({have} != {want}). Not running.")
rule = json.loads((ROOT / "prereg.json").read_text())


def ms(s):
    return calendar.timegm(time.strptime(s, "%Y-%m-%dT%H:%M:%SZ")) * 1000


tiers = json.loads(tiers_path.read_text())
holders = json.loads((raw / "cohort_holders.json").read_text()) if (raw / "cohort_holders.json").exists() else {}
bets = load_bets(raw, tiers)
for b in bets:
    if b["wallet"] in holders and b["tier"] == "discovered":
        b["tier"] = tiers.get(b["wallet"], "discovered")
start, end = ms(rule["test_start_utc"]), ms(rule["test_end_utc"])
wf = walk_forward(bets, rule, start, end)

rows, t2 = score_wallets(bets, rule["n_min"])
y, spec = load_results(raw)
census = json.loads((raw / "census.json").read_text()) if (raw / "census.json").exists() else None
fills_meta = [json.loads(p.read_text()) for p in (raw / "fills").glob("*.json")]
fills_meta = [{k: v for k, v in d.items() if k != "fills"} | {"n": len(d["fills"])} for d in fills_meta]
copied_wallets = Counter(c["wallet"] for c in wf["copies"])
by_tier = Counter(b["tier"] for b in bets)
herd_rows = [r for r in rows if r["tier"] in ("verified", "good")]

res = {
    "prereg_sha256": have,
    "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "rule": rule,
    "data": {
        "wallets_with_outcome_fills": len(fills_meta),
        "wallets_capped_by_api": sum(1 for d in fills_meta if d["capped"]),
        "cohort_wallets_screened": len(tiers),
        "cohort_wallets_holding_outcomes": len(holders),
        "herd_wallets_with_bets": len({b["wallet"] for b in bets if b["tier"] in ("verified", "good")}),
        "results_known": len(y),
        "bets": len(bets), "bets_wallets": len({b["wallet"] for b in bets}),
        "bets_by_tier": dict(by_tier),
        "wallets_ge_nmin": sum(1 for r in rows if r["eligible"]),
        "first_bet_utc": time.strftime("%Y-%m-%d", time.gmtime(min(b["t"] for b in bets) / 1000)),
        "last_bet_utc": time.strftime("%Y-%m-%d", time.gmtime(max(b["t"] for b in bets) / 1000)),
        "universe_census": ({"max_outcome_id": census["max_id"], "sampled": len(census["ids"]),
                             "settled_in_sample": sum(1 for v in census["ids"].values() if v and "settleFraction" in v),
                             "yes_share": (lambda xs: sum(xs) / len(xs) if xs else None)(
                                 [float(v["settleFraction"]) for v in census["ids"].values() if v and "settleFraction" in v])}
                            if census else None),
    },
    "tau2": t2,
    "calibration_all_bets": calibration_bins(bets),
    "calibration_eligible_wallets": calibration_bins([b for b in bets if b["wallet"] in {r["wallet"] for r in rows if r["eligible"]}]),
    "leaderboard": [{k: r[k] for k in ("wallet", "tier", "n", "edge", "se", "z", "shrunk", "bss", "brier_market", "brier_wallet",
                                       "logloss_market", "logloss_wallet", "pnl", "roi", "win_rate", "mean_price", "taker_share")}
                    for r in rows if r["eligible"]][:25],
    "raw_edge_top": [{k: r[k] for k in ("wallet", "tier", "n", "edge", "shrunk")}
                     for r in sorted(rows, key=lambda r: -r["edge"]) if r["n"] < rule["n_min"]][:10],
    "herd_leaderboard": [{k: r[k] for k in ("wallet", "tier", "n", "edge", "z", "shrunk", "eligible")} for r in herd_rows][:25],
    "test": {"folds": wf["folds"], "overall": wf["overall"], "copied_wallets": len(copied_wallets),
             "copies_by_tier": dict(Counter(c["tier"] for c in wf["copies"])),
             "copies_by_wallet_top": copied_wallets.most_common(10)},
}
(ROOT / "results.json").write_text(json.dumps(res, indent=1, default=str))
o = wf["overall"]
print("bets", len(bets), "eligible wallets", res["data"]["wallets_ge_nmin"], "tau2", round(t2, 6))
print("test copies", o.get("n"), "edge", o.get("mean_edge"), "ci", o.get("ci95"), "placebo", o.get("placebo"))
