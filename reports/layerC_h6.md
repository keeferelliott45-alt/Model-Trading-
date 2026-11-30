# Layer C h=6h report

Splits run: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44] (45), seeds [0, 1, 2, 3, 4], trial count N = 1213. Dates 2026-11-30.

### Layer C h=6 lgbm

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | 0.000 |
| share of splits Sharpe > 0 | 0.067 |
| PBO (12870 combos) | 0.521 |
| DSR (N=1213) | nan (SR/yr nan, SR0/period 0.1133) |
| SPA vs BTC buy-and-hold | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| SPA vs 60/40 BTC/GLD | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| bootstrap Sharpe p5 / median | nan / nan |
| bootstrap max DD median / p95 | 0.000 / 0.000 |
| P(losing year) | 0.000 |
| median split Sharpe, costs_x2 | 0.000 |
| median split Sharpe, delay_plus_1 | 0.000 |

| rule | result |
|---|---|
| rule1 | FAIL |
| rule2 | FAIL |
| rule3 | FAIL |
| rule4 | FAIL |
| rule5 | FAIL |
| all rules | FAIL |

Mean rank IC (final OOS): 0.0591

### Layer C h=6 catboost

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | 0.000 |
| share of splits Sharpe > 0 | 0.044 |
| PBO (12870 combos) | 0.521 |
| DSR (N=1213) | nan (SR/yr nan, SR0/period 0.1133) |
| SPA vs BTC buy-and-hold | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| SPA vs 60/40 BTC/GLD | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| bootstrap Sharpe p5 / median | nan / nan |
| bootstrap max DD median / p95 | 0.000 / 0.000 |
| P(losing year) | 0.000 |
| median split Sharpe, costs_x2 | 0.000 |
| median split Sharpe, delay_plus_1 | 0.000 |

| rule | result |
|---|---|
| rule1 | FAIL |
| rule2 | FAIL |
| rule3 | FAIL |
| rule4 | FAIL |
| rule5 | FAIL |
| all rules | FAIL |

Mean rank IC (final OOS): 0.0605

### Layer C h=6 mlp

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | 0.000 |
| share of splits Sharpe > 0 | 0.000 |
| PBO (12870 combos) | 0.521 |
| DSR (N=1213) | nan (SR/yr nan, SR0/period 0.1133) |
| SPA vs BTC buy-and-hold | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| SPA vs 60/40 BTC/GLD | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| bootstrap Sharpe p5 / median | nan / nan |
| bootstrap max DD median / p95 | 0.000 / 0.000 |
| P(losing year) | 0.000 |
| median split Sharpe, costs_x2 | 0.000 |
| median split Sharpe, delay_plus_1 | 0.000 |

| rule | result |
|---|---|
| rule1 | FAIL |
| rule2 | FAIL |
| rule3 | FAIL |
| rule4 | FAIL |
| rule5 | FAIL |
| all rules | FAIL |

Mean rank IC (final OOS): 0.0599

### Layer C h=6 blend

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | 0.000 |
| share of splits Sharpe > 0 | 0.022 |
| PBO (12870 combos) | 0.521 |
| DSR (N=1213) | nan (SR/yr nan, SR0/period 0.1133) |
| SPA vs BTC buy-and-hold | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| SPA vs 60/40 BTC/GLD | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| bootstrap Sharpe p5 / median | nan / nan |
| bootstrap max DD median / p95 | 0.000 / 0.000 |
| P(losing year) | 0.000 |
| median split Sharpe, costs_x2 | 0.000 |
| median split Sharpe, delay_plus_1 | 0.000 |

| rule | result |
|---|---|
| rule1 | FAIL |
| rule2 | FAIL |
| rule3 | FAIL |
| rule4 | FAIL |
| rule5 | FAIL |
| all rules | FAIL |

Mean rank IC (final OOS): 0.0641

## Timing (seconds per fit, mean over fits executed)

| kind | n | mean s |
|---|---|---|
| catboost | 16 | 4.4 |
| lgbm | 15 | 3.7 |
| mlp | 20 | 4.9 |
| selection | 3 | 10.6 |
| slope | 3 | 2.7 |

Wall time of this invocation: 371s
