# Preregistration: copy rule v1

Written and hashed before any score, edge or copy result was computed for the
test period. The machine-readable rule is `prereg.json`; its SHA-256 is in
`PREREGISTRATION.sha256`, committed before `results.json`. `scripts/run.py`
refuses to run if the file has changed.

## Question

Do the wallets with the best shrunk edge on already-settled HIP-4 outcome
bets keep beating the market price on their next bets, after a flat cost?

## Rule

- Pool: every wallet in the sample, herd cohort and discovered traders together.
- Test window: 25 Nov 2026 00:00 UTC to 8 Dec 2026 00:00 UTC, in folds of 3 days.
- At each fold start, train on bets placed and settled before it. Rank wallets
  with at least 20 bets by shrunk edge. Take the top 10 with shrunk edge above
  0.005 (half a cent per contract).
- In the fold, copy each picked wallet's bet once per outcome at its average
  entry price plus 0.01 (one cent). Skip an outcome if picked wallets disagree.
- Result per copy: `y - (p + cost)`.
- Interval: 95% cluster bootstrap by outcome, 2,000 draws, seed 11.
- Placebo: 1,000 random draws of the same number of eligible wallets per fold, seed 7.
- Cost grid: 0, 0.5, 1, 2, 3 cents.

## Success

The lower end of the 95% interval for the mean edge per copy at 1 cent is above
zero, and the rule beats at least 95% of placebo draws. Anything else is
reported as a null result. No value above may be changed after the lock.

## What was looked at before locking

Counts of bets per day and per wallet, and collection logs. No score, edge,
win rate or copy result of any bet on or after the test start. The data
snapshot the test reads is `data/snapshot.json.gz` (SHA-256 `07f07f3faae182912e0c52c22b40eaed6a49448b312cf10719329e929f4a31a1`),
frozen before locking.
