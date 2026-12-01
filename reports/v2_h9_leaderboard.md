# V2-H9 competition-model leaderboard (monthly, 9-asset v2 basket)

**Research only. No component has passed validation (D-037); nothing here may be called validated or an edge.** Rules are the v1 section 4 pass rules; the DSR >= 0.95 gate stays for any 'this works' claim or real capital.

Basket BTC, ETH, CRWV, AMD, AVGO, CEG, GLD, SLV, IREN (D-038); assets join once they have 252 rows of history (CRWV from 2026-03-17, IREN from 2022-11-04), no backfill. Evaluation rows 2016-12-21..2026-11-25 (2591 rows). Decision at the month-end close, fill at the next close, weights held constant until the next month-end. Target = cross-sectionally demeaned 21-business-day forward return (fill close to fill close + 21). Costs D-012/D-014/D-038 (Hyperliquid BTC/ETH 9.5 bps + funding + sqrt slippage; others 5 bps + slippage; borrow CRWV/IREN 3%/yr, others 0.5%/yr) on a $100k book. CPCV N=10, k=2 = 45 splits, label horizon 31 calendar days, embargo 30 days; ML models and Kelly (k, s) are fitted on each split's train rows only. A contestant's OOS series = mean of the 9 split nets in which each day is a test day. DSR trial count N = 1225 (after appending V2-H9, 6 configs). Date 2026-12-01.

PBO over the 6 contestants (CSCV, 16 blocks, 2591 rows): **0.004** (12870 combos).

## Leaderboard (sorted by median CPCV split Sharpe)

| contestant | median split Sharpe | splits positive /45 | costs x2 median | +1 day median | mean monthly net % | worst month % | max drawdown % | DSR | SPA p vs BTC | SPA p vs 60/40 |
|---|---|---|---|---|---|---|---|---|---|---|
| kelly (Hull bounded Kelly) | 1.199 | 42 | 1.181 | 1.166 | 0.75 | -4.94 | -12.1 | 0.7322 | 1.0000 | 1.0000 |
| trend (Layer B, monthly) | 0.807 | 36 | 0.721 | 0.839 | 0.27 | -2.40 | -9.6 | 0.1650 | 1.0000 | 1.0000 |
| gru (Jane Street GRU, online) | -0.180 | 18 | -0.218 | -0.211 | -0.08 | -4.56 | -19.7 | 0.0000 | 1.0000 | 1.0000 |
| lgbm (G-Research LightGBM) | -0.184 | 20 | -0.238 | -0.207 | -0.09 | -3.51 | -19.3 | 0.0000 | 1.0000 | 1.0000 |
| mlp (DRW MLP) | -0.233 | 18 | -0.287 | -0.314 | -0.09 | -3.31 | -16.4 | 0.0000 | 1.0000 | 1.0000 |
| reversal (Hull 4th place) | -0.590 | 9 | -0.593 | -0.386 | -0.28 | -6.32 | -33.7 | 0.0000 | 1.0000 | 1.0000 |

Benchmarks (full evaluation sample, same execution and cost model; SPA benchmarks themselves are gross BTC buy-and-hold and 0.6 BTC + 0.4 GLD):

| benchmark | Sharpe | mean monthly net % | worst month % | max drawdown % |
|---|---|---|---|---|
| equal-weight basket (monthly rebalanced, same costs) | 1.21 | 3.52 | -22.42 | -46.1 |
| 60/40 BTC/GLD (monthly rebalanced, same costs) | 0.95 | 3.42 | -24.37 | -63.0 |

Contestant full-sample OOS Sharpe (annualised, aggregated series): trend 0.72, reversal -0.55, kelly 1.23, lgbm -0.22, mlp -0.26, gru -0.21.

## Rules 1-5 (v1 section 4) and verdict

| contestant | rule1 median>0 | rule2 >=27/45 | rule3 PBO<0.5 | rule4 costs x2 >0 | rule5 +1 day >0 | DSR >= 0.95 | verdict |
|---|---|---|---|---|---|---|---|
| trend | PASS | PASS | PASS | PASS | PASS | FAIL | PASS (rules 1-5) |
| reversal | FAIL | FAIL | PASS | FAIL | FAIL | FAIL | FAIL |
| kelly | PASS | PASS | PASS | PASS | PASS | FAIL | PASS (rules 1-5) |
| lgbm | FAIL | FAIL | PASS | FAIL | FAIL | FAIL | FAIL |
| mlp | FAIL | FAIL | PASS | FAIL | FAIL | FAIL | FAIL |
| gru | FAIL | FAIL | PASS | FAIL | FAIL | FAIL | FAIL |

## Bootstrap (stationary, block 21, 10,000 paths, OOS aggregated series)

| contestant | Sharpe p5 | Sharpe median | max DD median | max DD p95 | P(losing year) |
|---|---|---|---|---|---|
| trend | 0.21 | 0.73 | 0.087 | 0.149 | 0.246 |
| reversal | -1.04 | -0.55 | 0.347 | 0.510 | 0.714 |
| kelly | 0.69 | 1.24 | 0.116 | 0.186 | 0.124 |
| lgbm | -0.74 | -0.22 | 0.206 | 0.350 | 0.602 |
| mlp | -0.81 | -0.27 | 0.198 | 0.331 | 0.611 |
| gru | -0.77 | -0.21 | 0.193 | 0.341 | 0.578 |

## Per-calendar-month net return % (last 24 months; the final month ends two bars before the last close because of the t+3 window)

| month | trend | reversal | kelly | lgbm | mlp | gru |
|---|---|---|---|---|---|---|
| 2024-12 | 0.07 | 1.38 | -0.79 | 1.36 | 0.43 | 0.46 |
| 2025-01 | 0.30 | 0.53 | 1.44 | 0.38 | 0.23 | 0.37 |
| 2025-02 | -1.09 | -0.11 | -2.43 | -0.02 | 0.60 | -0.62 |
| 2025-03 | 0.71 | -1.96 | -1.31 | -0.57 | 0.42 | 0.75 |
| 2025-04 | 0.35 | 0.62 | 1.17 | -0.30 | -0.45 | -0.91 |
| 2025-05 | -1.53 | 1.24 | 3.23 | 0.70 | -1.12 | -1.01 |
| 2025-06 | 0.74 | -1.52 | 2.58 | -0.11 | 0.79 | 2.50 |
| 2025-07 | 0.52 | 1.50 | 2.50 | 0.12 | 1.86 | 1.49 |
| 2025-08 | 1.72 | 0.46 | 1.87 | -3.20 | 0.85 | 3.03 |
| 2025-09 | 2.94 | -1.21 | 3.18 | -1.92 | -1.37 | 0.56 |
| 2025-10 | 1.48 | -0.18 | 3.05 | -0.81 | -1.02 | -2.69 |
| 2025-11 | -0.27 | -0.96 | -1.12 | -0.33 | 0.18 | 0.72 |
| 2025-12 | 0.16 | -1.06 | -0.35 | -0.55 | 0.86 | 0.49 |
| 2026-01 | 1.23 | 0.19 | 1.15 | 0.31 | 0.29 | -0.02 |
| 2026-02 | -0.27 | 0.41 | -1.11 | -0.99 | -2.39 | -1.28 |
| 2026-03 | -0.70 | 0.74 | -0.87 | -0.35 | 0.64 | 1.16 |
| 2026-04 | -0.14 | -0.89 | 3.07 | 1.27 | 0.38 | -0.29 |
| 2026-05 | 0.83 | -2.20 | 1.20 | -0.22 | -1.27 | -2.22 |
| 2026-06 | 0.45 | -1.15 | -2.48 | 0.19 | -0.62 | -1.12 |
| 2026-07 | -1.10 | 0.27 | -0.45 | 0.24 | 0.49 | 1.24 |
| 2026-08 | -0.71 | -0.43 | 1.86 | 0.07 | 0.64 | 0.02 |
| 2026-09 | 0.44 | -0.12 | 0.55 | -0.89 | -0.81 | -0.95 |
| 2026-10 | -0.45 | 1.76 | -3.29 | -1.60 | -1.62 | -1.16 |
| 2026-11 | 0.87 | -0.55 | -3.02 | -0.55 | 0.06 | -1.06 |

## Implementation notes

- LightGBM: 300 trees, lr 0.03, 15 leaves, min 100 per leaf, subsample 0.8, colsample 0.7 (fixed before the run; deterministic, 2 threads, seed 0). MLP: 64-32-16 SiLU, dropout 0.1, AdamW lr 1e-3 wd 1e-4, 50 epochs, batch 512, loss 0.6 MSE + 0.4 (1 - Pearson), seed 0. GRU: 1 layer hidden 32 + Linear(32,16)-SiLU-Linear(16,3), 63-day windows of the same 27 features, 10 epochs, batch 256, AdamW lr 5e-4 wd 0.01, grad clip 1.0, loss = main + 0.5 x mean(aux 5d, aux 10d); targets standardised by train std. Online step: one AdamW step (lr 3e-4, wd 0.01, optimizer state persists within a test run) after each month-end prediction on labels whose 21d window closed strictly before that decision row and not before the previous month-end, restricted to windows starting inside the test run; each contiguous test run restarts from the base model.
- ML weights: rank-demean predictions, gross 1, scale so sum(|w| x 60d EWMA vol) = 10%. Kelly: equal-weight long basket, per-asset mu (252d mean) and sigma^2 (63d variance), vol-normalised with the same approximation, smoothing 0.75 new + 0.25 previous; (k, s) chosen on each split's train rows by Sharpe over the 4-point grid; chosen counts {'(0.5, 50.0)': 0, '(0.5, 100.0)': 28, '(1.0, 50.0)': 15, '(1.0, 100.0)': 2}. Reversal: weight proportional to minus the cross-sectional rank of the 21d return, 10% vol, halved when the book's gross (pre-cost) equity is more than 10% below its trailing-63d peak at the rebalance. Trend: Layer B target_weights evaluated at month-ends only (no 25% hysteresis band).
- Benchmarks are executed with the same monthly decision/fill convention and costs; the first is equal-weight over the assets available that month, not a true buy-and-hold.

Wall time: 901s

## Orchestrator review (2026-12-01)
- `kelly` is long-only on the basket at a 10% vol target, so most of its Sharpe is basket beta: its 1.20 is about the same as the equal-weight basket's 1.21, and SPA p = 1.0 against both benchmarks. Read it as "risk-managed buy-and-hold", not as forecasting skill.
- The three competition ML models (LightGBM, MLP, GRU) all have negative medians on 9 assets at a monthly horizon. Ranking 9 names cross-sectionally leaves too few names and too few independent months for them to learn from.
- Accepted: the return matches the brief, and tests pass 145/145.
