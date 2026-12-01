# Layer C h=168h report

Research only. No component has passed validation (D-037).

Splits run: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44] (45), seeds [0, 1, 2, 3, 4], trial count N = 1238. Dates 2026-12-01.

### Layer C h=168 lgbm

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | -0.281 |
| share of splits Sharpe > 0 | 0.378 |
| PBO (12870 combos) | 0.195 |
| DSR (N=1238) | 0.0004 (SR/yr -0.04, SR0/period 0.3014) |
| SPA vs BTC buy-and-hold | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| SPA vs 60/40 BTC/GLD | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| bootstrap Sharpe p5 / median | -1.13 / -0.04 |
| bootstrap max DD median / p95 | 0.524 / 0.787 |
| P(losing year) | 0.595 |
| median split Sharpe, costs_x2 | -0.682 |
| median split Sharpe, delay_plus_1 | -0.405 |

| rule | result |
|---|---|
| rule1 | FAIL |
| rule2 | FAIL |
| rule3 | PASS |
| rule4 | FAIL |
| rule5 | FAIL |
| all rules | FAIL |

Mean rank IC (final OOS): 0.0760

### Layer C h=168 catboost

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | -0.426 |
| share of splits Sharpe > 0 | 0.311 |
| PBO (12870 combos) | 0.195 |
| DSR (N=1238) | 0.0000 (SR/yr -0.48, SR0/period 0.3014) |
| SPA vs BTC buy-and-hold | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| SPA vs 60/40 BTC/GLD | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| bootstrap Sharpe p5 / median | -1.40 / -0.46 |
| bootstrap max DD median / p95 | 0.556 / 0.802 |
| P(losing year) | 0.730 |
| median split Sharpe, costs_x2 | -0.747 |
| median split Sharpe, delay_plus_1 | -0.455 |

| rule | result |
|---|---|
| rule1 | FAIL |
| rule2 | FAIL |
| rule3 | PASS |
| rule4 | FAIL |
| rule5 | FAIL |
| all rules | FAIL |

Mean rank IC (final OOS): 0.0971

### Layer C h=168 mlp

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | 0.293 |
| share of splits Sharpe > 0 | 0.556 |
| PBO (12870 combos) | 0.195 |
| DSR (N=1238) | 0.0025 (SR/yr 0.35, SR0/period 0.3014) |
| SPA vs BTC buy-and-hold | p_consistent 0.4145 (lower 0.4145, upper 0.4145) |
| SPA vs 60/40 BTC/GLD | p_consistent 0.4597 (lower 0.4597, upper 0.4597) |
| bootstrap Sharpe p5 / median | -0.82 / 0.37 |
| bootstrap max DD median / p95 | 0.419 / 0.691 |
| P(losing year) | 0.428 |
| median split Sharpe, costs_x2 | 0.040 |
| median split Sharpe, delay_plus_1 | 0.260 |

| rule | result |
|---|---|
| rule1 | PASS |
| rule2 | FAIL |
| rule3 | PASS |
| rule4 | PASS |
| rule5 | PASS |
| all rules | FAIL |

Mean rank IC (final OOS): 0.1091

### Layer C h=168 blend

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | -0.079 |
| share of splits Sharpe > 0 | 0.444 |
| PBO (12870 combos) | 0.195 |
| DSR (N=1238) | 0.0012 (SR/yr 0.19, SR0/period 0.3014) |
| SPA vs BTC buy-and-hold | p_consistent 0.4581 (lower 0.4581, upper 0.4581) |
| SPA vs 60/40 BTC/GLD | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| bootstrap Sharpe p5 / median | -0.92 / 0.21 |
| bootstrap max DD median / p95 | 0.473 / 0.745 |
| P(losing year) | 0.489 |
| median split Sharpe, costs_x2 | -0.445 |
| median split Sharpe, delay_plus_1 | -0.049 |

| rule | result |
|---|---|
| rule1 | FAIL |
| rule2 | FAIL |
| rule3 | PASS |
| rule4 | FAIL |
| rule5 | FAIL |
| all rules | FAIL |

Mean rank IC (final OOS): 0.0979

## Timing (seconds per fit, mean over fits executed)

| kind | n | mean s |
|---|---|---|
| catboost | 225 | 4.0 |
| lgbm | 225 | 4.0 |
| mlp | 225 | 5.4 |
| selection | 45 | 17.0 |
| slope | 45 | 3.0 |

Wall time of this invocation: 46s
