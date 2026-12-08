<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.svg">
  <img src="assets/banner-light.svg" alt="outcome-herd" width="100%">
</picture>

[![Paper / untested](https://img.shields.io/badge/paper-untested-C45C26?style=flat&labelColor=4A453C)](METHOD.md#7-limits)
[![Read-only](https://img.shields.io/badge/hyperliquid-read--only-C45C26?style=flat&labelColor=4A453C)](scripts/collect.py)
[![Python 3](https://img.shields.io/badge/python-3-C45C26?style=flat&labelColor=4A453C)](requirements.txt)
[![Live report](https://img.shields.io/badge/report-live-C45C26?style=flat&labelColor=4A453C)](https://prafullj0shi.github.io/outcome-herd/)

Which wallets bet well on Hyperliquid's HIP-4 outcome (prediction) markets, and does copying them beat the market price? outcome-herd reads every outcome market's settled result and a sample of wallets' fills, scores each wallet against the results (edge, Brier score, log loss, with shrinkage so lucky small samples do not top the board), locks a copy rule with a SHA-256 hash, and then runs a blind walk-forward copy test with costs and a 95% interval. It only reads the public info API. It never places, changes or cancels an order. Paper / untested, not financial advice.

**Result (locked test, 25 Nov to 8 Dec 2026).** Following the top ten wallets won 6.7 cents per 1-dollar contract after a 1-cent cost (95% interval 2.5 to 11.0; 359 copies from 12 wallets, five 3-day folds). Random wallets from the same pool had a median of -1.9 cents; the rule beat all 1,000 draws. That meets the success rule written down beforehand. The sample is small, the copy price is the wallet's average entry (optimistic), and one wallet supplied 39% of the copies. Without it the result is +10.3 cents (4.5 to 15.8). Wallets from the perpetuals herd (verified and good tiers) showed no outcome skill: median edge -1.7 and -2.0 cents among those with 20 or more bets. Full numbers, charts and limits: [the report](https://prafullj0shi.github.io/outcome-herd/).

## Files

| File | What it is |
|---|---|
| `DESIGN.md` | Visual rules, written first |
| `METHOD.md` | Every step, formula and limit in plain words |
| `PREREGISTRATION.md`, `prereg.json`, `PREREGISTRATION.sha256` | The locked rule and its hash |
| `data/snapshot.json.gz` | The frozen bets the test reads (no scores) |
| `results.json` | Output of the locked test |
| `exploratory.json` | Fragility checks run after the test; not preregistered |
| `scripts/collect.py` | Read-only collector (outcomeMeta, settledOutcome, recentTrades, userFills) |
| `scripts/run.py` | Verifies the hash, then runs the test |
| `outcome_herd/` | Bets, scoring, copy test |
| `docs/` | The GitHub Pages report |

## Reproduce

```
pip install -r requirements.txt
python3 scripts/run.py          # checks the hash, writes results.json
python3 scripts/exploratory.py  # post-test checks
python3 scripts/build_site.py   # rebuilds docs/index.html
```

`scripts/collect.py` re-collects raw data from the public API; it takes about two hours at a polite request rate. Fresh data will give different numbers.

## What is new

[HyperOdds](https://usehyperodds.com/results/calibration) publishes market-level HIP-4 calibration and names no wallet. [citefirst](https://github.com/PrafullJ0shi/citefirst) writes sourced evidence notes for Delphi markets. This repo adds the wallet axis: who beats the price, whether shrinkage leaves anyone standing, and whether following them pays under a rule fixed first.

## Limits

Two weeks of test data, 12 wallets copied, a copy price that flatters a real copier, a sample found from recent trades, and one preregistered test. Treat the result as a lead to re-test, not a strategy.

MIT licence.
