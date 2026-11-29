# Harness acceptance (synthetic, seed 7, 2,000 days x 20 assets)

Synthetic data only; not a strategy trial (nothing appended to TRIAL_LOG).

**Planted edge: PASS** (rules 1-5 True, SPA p_consistent < 0.05 vs both benchmarks, DSR >= 0.95 at N=1)

### Planted edge (N=1)

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | 8.664 |
| share of splits Sharpe > 0 | 1.000 |
| PBO (12870 combos) | 0.000 |
| DSR (N=1) | 1.0000 (SR/yr 8.69, SR0/period 0.0000) |
| SPA vs btc | p_consistent 0.0000 (lower 0.0000, upper 0.0000) |
| SPA vs 60_40 | p_consistent 0.0000 (lower 0.0000, upper 0.0000) |
| bootstrap Sharpe p5 / median | 8.00 / 8.71 |
| bootstrap max DD median / p95 | 0.038 / 0.053 |
| P(losing year) | 0.000 |
| median split Sharpe, costs_x2 | 7.149 |
| median split Sharpe, delay_plus_1 | 7.768 |

| rule | result |
|---|---|
| rule1 | PASS |
| rule2 | PASS |
| rule3 | PASS |
| rule4 | PASS |
| rule5 | PASS |
| all rules | PASS |

**Pure noise: FAIL (not rejected as required)** (DSR < 0.95 at N=1,199, PBO in [0.3,0.7], SPA p_consistent > 0.1)

### Pure noise (N=1,199)

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | -1.523 |
| share of splits Sharpe > 0 | 0.022 |
| PBO (12870 combos) | 0.936 |
| DSR (N=1199) | 0.0000 (SR/yr -1.58, SR0/period 0.0740) |
| SPA vs btc | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| SPA vs 60_40 | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| bootstrap Sharpe p5 / median | -2.34 / -1.58 |
| bootstrap max DD median / p95 | 0.693 / 0.813 |
| P(losing year) | 0.939 |
| median split Sharpe, costs_x2 | -3.019 |
| median split Sharpe, delay_plus_1 | -1.314 |

| rule | result |
|---|---|
| rule1 | FAIL |
| rule2 | FAIL |
| rule3 | FAIL |
| rule4 | FAIL |
| rule5 | FAIL |
| all rules | FAIL |
