# Layer A report (regime p_t)

Scaled (basket x p_t) vs unscaled (basket x 1) 9-name inverse-vol basket, daily, sample 2021-05-13..2026-11-24 (1444 business days), 45 CPCV splits per config (one model per split, D-026), annualisation 252, trial count N = 1218. Prereg §4 rules are applied to the daily scaled-minus-unscaled net difference. Date 2026-11-30.

PBO across the 3 configs (CSCV on the pooled-OOS difference series): 0.471 (12870 combos).

### Layer A hmm2: scaled minus unscaled

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | -0.800 |
| share of splits Sharpe > 0 | 0.156 |
| PBO (12870 combos) | 0.471 |
| DSR (N=1218) | 0.0000 (SR/yr -0.92, SR0/period 0.0872) |
| SPA vs 0 (scaled-minus-unscaled) | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| SPA vs BTC buy-and-hold (scaled book) | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| SPA vs 60/40 BTC/GLD (scaled book) | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| bootstrap Sharpe p5 / median | -1.63 / -0.93 |
| bootstrap max DD median / p95 | 0.711 / 0.852 |
| P(losing year) | 0.864 |
| median split Sharpe, costs_x2 | -0.784 |
| median split Sharpe, delay_plus_1 | -0.909 |

| rule | result |
|---|---|
| rule1 | FAIL |
| rule2 | FAIL |
| rule3 | FAIL |
| rule4 | FAIL |
| rule5 | FAIL |
| all rules | FAIL |

Context: full-sample pooled-OOS Sharpe scaled book 0.51, unscaled book 0.84, difference -0.92; positive splits 7/45; mean p_t 0.49.

### Layer A hmm3: scaled minus unscaled

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | -0.871 |
| share of splits Sharpe > 0 | 0.111 |
| PBO (12870 combos) | 0.471 |
| DSR (N=1218) | 0.0000 (SR/yr -0.94, SR0/period 0.0872) |
| SPA vs 0 (scaled-minus-unscaled) | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| SPA vs BTC buy-and-hold (scaled book) | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| SPA vs 60/40 BTC/GLD (scaled book) | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| bootstrap Sharpe p5 / median | -1.62 / -0.95 |
| bootstrap max DD median / p95 | 0.802 / 0.910 |
| P(losing year) | 0.877 |
| median split Sharpe, costs_x2 | -0.871 |
| median split Sharpe, delay_plus_1 | -0.965 |

| rule | result |
|---|---|
| rule1 | FAIL |
| rule2 | FAIL |
| rule3 | FAIL |
| rule4 | FAIL |
| rule5 | FAIL |
| all rules | FAIL |

Context: full-sample pooled-OOS Sharpe scaled book 0.39, unscaled book 0.84, difference -0.94; positive splits 5/45; mean p_t 0.25.

### Layer A logit: scaled minus unscaled

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | -0.830 |
| share of splits Sharpe > 0 | 0.267 |
| PBO (12870 combos) | 0.471 |
| DSR (N=1218) | 0.0000 (SR/yr -0.69, SR0/period 0.0872) |
| SPA vs 0 (scaled-minus-unscaled) | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| SPA vs BTC buy-and-hold (scaled book) | p_consistent 0.5081 (lower 0.5081, upper 0.5081) |
| SPA vs 60/40 BTC/GLD (scaled book) | p_consistent 0.4338 (lower 0.4338, upper 0.4338) |
| bootstrap Sharpe p5 / median | -1.42 / -0.70 |
| bootstrap max DD median / p95 | 0.464 / 0.633 |
| P(losing year) | 0.786 |
| median split Sharpe, costs_x2 | -0.822 |
| median split Sharpe, delay_plus_1 | -0.579 |

| rule | result |
|---|---|
| rule1 | FAIL |
| rule2 | FAIL |
| rule3 | FAIL |
| rule4 | FAIL |
| rule5 | FAIL |
| all rules | FAIL |

Context: full-sample pooled-OOS Sharpe scaled book 0.89, unscaled book 0.84, difference -0.69; positive splits 12/45; mean p_t 0.62.

Notes: each config's pooled p_t is the average of the p_t of the 9 splits in which a row is a test row; it feeds only the full-history difference series used for DSR, SPA, bootstrap and PBO (split Sharpes use per-split books). Purge widths: HMM 1 trading day (3 calendar days), logistic 20 trading days (28 calendar days). Label for the logistic: compounded 20-day forward return of the 9-name equal-risk basket (D-034) > 0; prereg §2 wording says equal-weight 11-asset basket.

Wall time: 38s
