# Layer C h=24h report

Splits run: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44] (45), seeds [0, 1, 2, 3, 4], trial count N = 1203. Dates 2026-11-29.

### Layer C h=24 lgbm

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | 0.000 |
| share of splits Sharpe > 0 | 0.467 |
| PBO (12870 combos) | 0.186 |
| DSR (N=1203) | 0.0031 (SR/yr 0.38, SR0/period 0.1132) |
| SPA vs BTC buy-and-hold | p_consistent 0.3182 (lower 0.3182, upper 0.3182) |
| SPA vs 60/40 BTC/GLD | p_consistent 0.3271 (lower 0.3271, upper 0.3271) |
| bootstrap Sharpe p5 / median | -0.58 / 0.39 |
| bootstrap max DD median / p95 | 0.908 / 0.991 |
| P(losing year) | 0.619 |
| median split Sharpe, costs_x2 | -0.158 |
| median split Sharpe, delay_plus_1 | -0.083 |

| rule | result |
|---|---|
| rule1 | FAIL |
| rule2 | FAIL |
| rule3 | PASS |
| rule4 | FAIL |
| rule5 | FAIL |
| all rules | FAIL |

Mean rank IC (final OOS): 0.0654

### Layer C h=24 catboost

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | -0.057 |
| share of splits Sharpe > 0 | 0.422 |
| PBO (12870 combos) | 0.186 |
| DSR (N=1203) | 0.0000 (SR/yr -0.42, SR0/period 0.1132) |
| SPA vs BTC buy-and-hold | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| SPA vs 60/40 BTC/GLD | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| bootstrap Sharpe p5 / median | -1.47 / -0.40 |
| bootstrap max DD median / p95 | 0.992 / 1.000 |
| P(losing year) | 0.872 |
| median split Sharpe, costs_x2 | -0.134 |
| median split Sharpe, delay_plus_1 | -0.143 |

| rule | result |
|---|---|
| rule1 | FAIL |
| rule2 | FAIL |
| rule3 | PASS |
| rule4 | FAIL |
| rule5 | FAIL |
| all rules | FAIL |

Mean rank IC (final OOS): 0.0764

### Layer C h=24 mlp

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | 0.158 |
| share of splits Sharpe > 0 | 0.556 |
| PBO (12870 combos) | 0.186 |
| DSR (N=1203) | 0.0118 (SR/yr 0.69, SR0/period 0.1132) |
| SPA vs BTC buy-and-hold | p_consistent 0.1648 (lower 0.1648, upper 0.1648) |
| SPA vs 60/40 BTC/GLD | p_consistent 0.1586 (lower 0.1586, upper 0.1586) |
| bootstrap Sharpe p5 / median | -0.27 / 0.70 |
| bootstrap max DD median / p95 | 0.923 / 0.994 |
| P(losing year) | 0.560 |
| median split Sharpe, costs_x2 | 0.012 |
| median split Sharpe, delay_plus_1 | 0.136 |

| rule | result |
|---|---|
| rule1 | PASS |
| rule2 | FAIL |
| rule3 | PASS |
| rule4 | PASS |
| rule5 | PASS |
| all rules | FAIL |

Mean rank IC (final OOS): 0.0812

### Layer C h=24 blend

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | 0.053 |
| share of splits Sharpe > 0 | 0.511 |
| PBO (12870 combos) | 0.186 |
| DSR (N=1203) | 0.0074 (SR/yr 0.57, SR0/period 0.1132) |
| SPA vs BTC buy-and-hold | p_consistent 0.2229 (lower 0.2229, upper 0.2229) |
| SPA vs 60/40 BTC/GLD | p_consistent 0.2184 (lower 0.2184, upper 0.2184) |
| bootstrap Sharpe p5 / median | -0.43 / 0.58 |
| bootstrap max DD median / p95 | 0.937 / 0.996 |
| P(losing year) | 0.591 |
| median split Sharpe, costs_x2 | 0.000 |
| median split Sharpe, delay_plus_1 | 0.007 |

| rule | result |
|---|---|
| rule1 | PASS |
| rule2 | FAIL |
| rule3 | PASS |
| rule4 | FAIL |
| rule5 | PASS |
| all rules | FAIL |

Mean rank IC (final OOS): 0.0798

## Timing (seconds per fit, mean over fits executed)

| kind | n | mean s |
|---|---|---|
| catboost | 225 | 3.8 |
| lgbm | 225 | 3.5 |
| mlp | 225 | 3.7 |
| selection | 45 | 9.6 |
| slope | 45 | 2.6 |

Wall time of this invocation: 47s
