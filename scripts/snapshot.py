"""Freeze the collected data into data/snapshot.json.gz: bets (no scores), wallet meta, census.
Usage: python3 scripts/snapshot.py RAW_DIR TIERS_JSON
No score, edge or test result is computed here."""
import gzip, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from outcome_herd.data import load_bets, load_results

ROOT = Path(__file__).resolve().parents[1]
raw, tiers = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text())
holders = json.loads((raw / "cohort_holders.json").read_text())
bets = load_bets(raw, {a: t for a, t in tiers.items() if a in holders})
y, _ = load_results(raw)
meta = []
for p in (raw / "fills").glob("*.json"):
    d = json.loads(p.read_text())
    meta.append({"user": d["user"], "src": d["src"], "pages": d["pages"], "capped": d["capped"], "n": len(d["fills"])})
snap = {"bets": bets, "fills_meta": meta, "cohort_screened": len(tiers), "cohort_holders": len(holders),
        "results_known": len(y), "census": json.loads((raw / "census.json").read_text())}
with gzip.open(ROOT / "data" / "snapshot.json.gz", "wt") as f:
    json.dump(snap, f, separators=(",", ":"))
print(len(bets), "bets", len(meta), "wallets")
