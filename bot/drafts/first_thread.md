# First public thread — DRAFT for owner review (D-037)

Status: draft, not posted. Account must have X's "Automated" label (D-009). Repo link lives in the bio/pinned post only (link-free posts). `@HANDLE` = owner's human account, to be filled in.

Images (D-024, auto-rendered from repo data): post 4 = scorecard table; post 6 = chart of required Sharpe vs years of history at N = 1, 20, 1,219, with the trend sleeve's 0.7 marked.

## 1/9 (258 chars)

```
We spent weeks building a crypto + macro trading model the strict way: rules written first, every test counted, nothing tuned after the fact.

Result: nothing passed. Here's why that's the finding.

Nothing here has passed validation. Research, not a signal.
```

## 2/9 (257 chars)

```
Before running anything, we froze the features, horizons, models, costs (~19 bps a round trip) and pass/fail tests in a public pre-registration.

Every configuration tried is logged. 1,219 so far.

Nothing here has passed validation. Research, not a signal.
```

## 3/9 (264 chars)

```
What we tested:
- alt-coin ranking (LightGBM, CatBoost, small neural net)
- a risk-on/risk-off regime model
- trend on BTC, ETH, chips, power, copper, gold, silver, data centers
- a 5-factor crypto blend

Nothing here has passed validation. Research, not a signal.
```

## 4/9 (254 chars)

```
Scorecard:
Alt ranking: real signal, but the edge per trade is smaller than costs. Fails.
Regime model: made things worse. Fails.
Trend: best of the lot, Sharpe ~0.7 out of sample. Still fails.

Nothing here has passed validation. Research, not a signal.
```

## 5/9 (247 chars)

```
Why does trend fail at 0.7?

1,219 tries means some look good by luck. The Deflated Sharpe Ratio (Bailey & López de Prado) corrects for that. Clearing it at 95% confidence takes roughly:

Nothing here has passed validation. Research, not a signal.
```

## 6/9 (256 chars)

```
Sharpe needed vs years of history, after 1,219 tries:
2 years: ~3.3
5.5 years: ~2.1
9 years: ~1.65
20 years: ~1.1

Honest strategies usually land at 0.4-0.9. Our trend sleeve: ~0.7 over ~9 years.

Nothing here has passed validation. Research, not a signal.
```

## 7/9 (267 chars)

```
That's the real finding. With this much searching and this much history, an edge in crypto basically can't be proven. Not 'the model is broken': the bar is that high.

Most backtests you see never apply it.

Nothing here has passed validation. Research, not a signal.
```

## 8/9 (238 chars)

```
Next: we'll run the least-correlated pieces (trend + factor blend) as a paper track. Fake money, real prices, full costs. Its only job is catching bugs. We won't claim it works.

Nothing here has passed validation. Research, not a signal.
```

## 9/9 (196 chars)

```
The rules, every failed test and the math are public (link in bio). This account is automated and run by @HANDLE. Not financial advice.

Nothing here has passed validation. Research, not a signal.
```

## Compliance check (D-009, D-010, D-013, D-037)
- No imperatives (no buy/sell/get in), no price targets, no hype emoji, no personalized advice.
- Every post carries the D-037 statement; no edge is claimed anywhere.
- No holding tag needed: no positions are held or mentioned.
- Numbers match reports/ and prereg/PREREG_v2_DRAFT.md.
