# Method

This file explains every step of outcome-herd in plain words: what is done,
the formula, and why. It is written so that someone who has never seen the
code can check the work. Paper / untested, not financial advice. Read-only:
nothing here places, changes or cancels an order.

## 0. The question

On Hyperliquid's HIP-4 outcome markets, each contract pays 1 USDC if its side
wins and 0 if it loses. So the price of a side is the market's probability
that it wins. A price of 0.70 says "70%".

If some wallets are genuinely better forecasters than the market, two things
should be true:

1. Their past bets won more often than the prices they paid implied.
2. That skill should carry forward: copying their new bets, after costs,
   should beat simply trusting the market price.

Point 1 is easy to find by luck. Point 2 is the real test. This project
measures both and only believes point 2.

## 1. Markets and results

- `outcomeMeta` (public info API) lists the outcomes that are open now.
- `settledOutcome` returns one settled outcome: its spec and `settleFraction`,
  the amount one Yes share paid (1 for Yes, 0 for No, rarely 0.5 or a
  fraction for scalar markets).
- A wallet's own fills also carry results: when a held position settles, the
  fill history shows a row with `dir = "Settlement"` and a price of 1 or 0.

Each side of an outcome trades as its own coin, `#` followed by
`10 x outcome + side`. Side 0 is Yes, side 1 is No.

**Why not download every outcome?** Outcome ids now run past 63,000 and about
8,000 markets settle each week, most of them 5-minute and daily price
binaries. One `settledOutcome` call costs 20 of the public API's 1,200
weight per minute, which other tools on the same machine also use. So the
project takes results for the outcomes the sample wallets actually traded (from
their Settlement fills, then `settledOutcome` for the rest, capped), and
describes the full universe from a random sample of ids. Both counts are in
the results file.

## 2. Wallets

Two sources:

- **Herd cohort.** The verified and good tiers of
  [herd-of-top-traders](https://github.com/PrafullJ0shi/herd-of-top-traders):
  wallets that passed its screens for being real, profitable perp traders.
  Each is checked with `spotClearinghouseState` (outcome balances appear as
  `+<coin>`), and the ones holding outcome shares are kept.
- **Outcome traders.** `recentTrades` on the Yes coin of every open outcome
  lists both wallets of each trade. Every wallet seen is kept.

For each wallet the project reads its fills with `userFills` (newest 2,000)
and, when that page is full, one older page with `userFillsByTime`. So a very
active wallet shows at most about 4,000 fills, which can be only recent days.
190 of the 302 wallets hit that cap. (The API itself serves only a wallet's
10,000 newest fills.)

## 3. From fills to bets

Every fill is rewritten as a bet on Yes or on No:

- buying Yes or selling No adds Yes exposure, `d = +1`
- buying No or selling Yes adds No exposure, `d = -1`
- the fill's price as a Yes price is `q = px` for a Yes fill and `q = 1 - px`
  for a No fill.

A **bet** is one wallet on one outcome. Its net Yes exposure is
`E = sum(d x size)` and its gross size is `G = sum(size)`.

- If `|E| < 0.5 x G` the wallet traded both ways about equally. That is market
  making or hedging, not a forecast, and the outcome is left out of the
  wallet's record.
- Otherwise the bet's direction is the sign of `E`. Its entry price `p` is the
  size-weighted average price the wallet paid for that side, and its result
  `y` is what that side paid at settlement (1, 0, or a fraction).

One bet per wallet per outcome means a bot that sends 400 fills into one
market counts once, not 400 times. Sample sizes below are counted in bets
(distinct outcomes), never in fills.

## 4. Scoring a wallet

### Edge

For one bet the edge is `y - p`: what the side paid minus what the wallet
paid for it. If the market price were exactly right, the average of `y - p`
would be zero. A wallet's mean edge is

    edge = (1/n) x sum(y_i - p_i)

It reads as "cents won per 1-dollar contract, beyond what the price implied".

### Is it more than luck?

If the market is right, one bet's `y - p` has variance `p(1 - p)`. So the
mean edge of n bets has standard error

    se = sqrt( mean(p_i (1 - p_i)) / n )

and `z = edge / se`. A z of 2 is roughly a 1 in 40 chance of looking that good
by luck alone, for one wallet. With hundreds of wallets, several will reach
z = 2 by luck. That is why the next step exists.

### Shrinkage

A wallet with 6 bets and a 30-cent edge is almost certainly lucky. A wallet
with 400 bets and a 3-cent edge might not be. Shrinkage pulls each wallet's
edge toward zero (the market) by how noisy its record is:

    shrunk = edge x tau2 / (tau2 + se^2)

- `se^2` is the noise in this wallet's estimate (above).
- `tau2` is how much true skill varies between wallets. It is estimated from
  all wallets with at least `n_min` bets, as the spread of their edges minus
  the part the noise alone would produce:
  `tau2 = max(0, variance of edges - mean of se^2)`.

If `tau2` comes out as zero, the spread of edges is fully explained by luck,
and every shrunk edge is zero. That is an honest answer, not a bug. Wallets
with fewer than `n_min` bets are shown but cannot be ranked or copied.

### Brier score and log loss

Both compare a forecast `f` with a result `y` (lower is better):

    Brier    = (f - y)^2
    log loss = -( y ln f + (1 - y) ln(1 - f) )

The market's forecast for a bet is the price paid, `p`. The wallet's forecast
is the price nudged by its skill: `f = p + shrunk edge`, clipped to
[0.005, 0.995]. To keep a bet from grading itself, the shrunk edge used for
bet i is computed from the wallet's other bets only (leave one out).

The **Brier skill score** is `1 - Brier(wallet) / Brier(market)`. Above zero,
following the wallet improved on the price; at zero it added nothing.
Log loss punishes confident misses much harder than Brier, so it catches a
wallet that is right often but badly wrong on longshots.

### Calibration bins

Bets are grouped by the price paid, in ten bins of 0.10 (0 to 0.10, ... ,
0.90 to 1.00). For each bin: the number of bets, the mean price, and the share
that won, with a 95% interval `win rate +- 1.96 x sqrt(w(1 - w)/n)`. A
calibrated forecaster sits on the diagonal (won as often as priced). A skilled
bettor sits above it: its sides won more often than the prices said.

## 5. Preregistration

The copy rule is written in `PREREGISTRATION.md` and `prereg.json`, and the
SHA-256 hash of `prereg.json` is committed to the repo before the test period
is scored. The test script refuses to run if the hash does not match. Git
history shows the order: the hash commit comes before the results commit.

Why: with enough knobs (how many wallets, which threshold, which cost), some
setting always looks good on any data. Fixing the knobs before looking, and
proving it with a hash and a timestamp, removes that option.

What was looked at before locking: the bet counts per day (to choose a test
window with enough data) and results from the development period before the
test window. No result from the test window.

## 6. The blind walk-forward copy test

The test window is cut into folds (see `prereg.json`). At the start of each
fold:

1. Take only bets whose results were public before that moment. (A bet placed
   earlier but settled later is left out, because its result was unknown.)
2. Score every wallet on those bets, as in step 4.
3. Pick the top `top_k` wallets by shrunk edge, among those with at least
   `n_min` bets and a shrunk edge above `min_shrunk`.

During the fold, every new bet by a picked wallet is copied once: same side,
at the wallet's own average price plus a cost. If two picked wallets bet the
same outcome the same way, it is copied once; if they disagree, it is skipped.

- **Cost.** `cost` is added to the price of every copy (a copier is later than
  the wallet and pays the spread). Results are also shown for a grid of costs.
- **Per copy result.** `y - (p + cost)`, in cents per 1-dollar contract.
- **Interval.** Bets on the same outcome share one result, so the 95%
  interval resamples whole outcomes (cluster bootstrap, 2,000 draws).

Baselines:

- **Market price.** Buying at the price has an expected result of zero if the
  price is right; minus the cost, it is `-cost`. This is the line to beat.
- **Everyone.** Every test-window bet by every sample wallet, copied the same
  way. Shows whether the wallet sample as a whole had an edge.
- **Placebo.** The same number of wallets per fold, picked at random from the
  eligible pool, 1,000 times. If the rule does not beat most placebo draws,
  the ranking added nothing.

## 7. Limits

- **Survivorship.** Outcome traders are found through recent trades, so the
  sample leans to wallets active now. Herd wallets are found through current
  outcome balances, so herd wallets that traded outcomes earlier and stopped
  are missed.
- **History depth.** The collector reads at most two pages (about 4,000 fills)
  per wallet. For busy bots that is days or weeks, not months.
- **Copy price look-ahead.** A bet's entry price is the volume-weighted
  average over the whole position, but the copy is placed at the time of the
  first fill. A real copier would see the first fill's price, not the average,
  so the test is optimistic by an unknown amount.
- **Results coverage.** Outcomes with no Settlement fill in the sample and
  beyond the `settledOutcome` cap are dropped. That is random with respect to
  wallet skill, but it shrinks samples.
- **Copy price.** Copies use the wallet's own price plus a flat cost. A real
  copier sees the fill late and may face a moved book, thin depth, or no
  liquidity at all. The cost grid shows how fast any edge disappears.
- **Two-sided flow.** Market makers earn the spread and rebates, which a
  copier cannot. Their two-sided outcomes are removed, but a maker that leans
  one way still counts.
- **Short history.** HIP-4 went live in May 2026. A few weeks of test data is
  a small sample, and the interval says so.

Paper / untested. Not financial advice.

## 8. What the locked test found

Locked values: at least 20 bets, top 10 wallets with shrunk edge above 0.005,
3-day folds from 25 Nov to 8 Dec 2026, cost 1 cent.

- 359 copies from 12 wallets. Mean result +6.74 cents per contract after cost,
  95% interval 2.54 to 11.02. Hit rate 58.8% against a mean price of 51.0%.
- Random wallets (1,000 draws): median -1.87 cents, 95th percentile +1.46.
  The rule beat 100% of draws. Copying every bet: -1.32 cents (-2.33 to -0.38).
- The success rule (interval above zero, beats 95% of placebo) is met.
- Exploratory, after the test: one wallet supplied 38.7% of copies; without it,
  +10.3 cents (4.5 to 15.8). Copies priced under 20 cents lost 8.7 cents.
  Verified and good herd wallets showed median edges of -1.7 and -2.0 cents.

One pass of one rule on two weeks of data. See the limits above.
