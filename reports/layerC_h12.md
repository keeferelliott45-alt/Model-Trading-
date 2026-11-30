# Layer C h=12h report

Splits run: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44] (45), seeds [0, 1, 2, 3, 4], trial count N = 1209. Dates 2026-11-30.

### Layer C h=12 lgbm

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | 0.000 |
| share of splits Sharpe > 0 | 0.333 |
| PBO (12870 combos) | 0.552 |
| DSR (N=1209) | 0.0046 (SR/yr 0.46, SR0/period 0.1133) |
| SPA vs BTC buy-and-hold | p_consistent 0.2825 (lower 0.2825, upper 0.2825) |
| SPA vs 60/40 BTC/GLD | p_consistent 0.2885 (lower 0.2885, upper 0.2885) |
| bootstrap Sharpe p5 / median | -0.49 / 0.47 |
| bootstrap max DD median / p95 | 0.865 / 0.984 |
| P(losing year) | 0.531 |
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

Mean rank IC (final OOS): 0.0656

### Layer C h=12 catboost

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | 0.000 |
| share of splits Sharpe > 0 | 0.289 |
| PBO (12870 combos) | 0.552 |
| DSR (N=1209) | 0.0024 (SR/yr 0.32, SR0/period 0.1133) |
| SPA vs BTC buy-and-hold | p_consistent 0.3576 (lower 0.3576, upper 0.3576) |
| SPA vs 60/40 BTC/GLD | p_consistent 0.3685 (lower 0.3685, upper 0.3685) |
| bootstrap Sharpe p5 / median | -0.74 / 0.34 |
| bootstrap max DD median / p95 | 0.914 / 0.994 |
| P(losing year) | 0.578 |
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

Mean rank IC (final OOS): 0.0714

### Layer C h=12 mlp

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | 0.000 |
| share of splits Sharpe > 0 | 0.311 |
| PBO (12870 combos) | 0.552 |
| DSR (N=1209) | 0.0009 (SR/yr 0.13, SR0/period 0.1133) |
| SPA vs BTC buy-and-hold | p_consistent 0.4418 (lower 0.4418, upper 0.4418) |
| SPA vs 60/40 BTC/GLD | p_consistent 0.4670 (lower 0.4670, upper 0.4670) |
| bootstrap Sharpe p5 / median | -0.83 / 0.14 |
| bootstrap max DD median / p95 | 0.927 / 0.994 |
| P(losing year) | 0.676 |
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

Mean rank IC (final OOS): 0.0709

### Layer C h=12 blend

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | 0.000 |
| share of splits Sharpe > 0 | 0.333 |
| PBO (12870 combos) | 0.552 |
| DSR (N=1209) | 0.0015 (SR/yr 0.22, SR0/period 0.1133) |
| SPA vs BTC buy-and-hold | p_consistent 0.3904 (lower 0.3904, upper 0.3904) |
| SPA vs 60/40 BTC/GLD | p_consistent 0.4076 (lower 0.4076, upper 0.4076) |
| bootstrap Sharpe p5 / median | -0.75 / 0.23 |
| bootstrap max DD median / p95 | 0.938 / 0.996 |
| P(losing year) | 0.656 |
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

Mean rank IC (final OOS): 0.0745

## Timing (seconds per fit, mean over fits executed)

| kind | n | mean s |
|---|---|---|
| catboost | 205 | 4.0 |
| lgbm | 205 | 4.7 |
| mlp | 205 | 4.0 |
| selection | 41 | 22.0 |
| slope | 41 | 2.6 |

Wall time of this invocation: 3678s
