# Layer B report (time-series trend)

`basket11` (11-asset basket, D-034 rules) is the **traded** config; `etf20` (trend/tsmom.py rules unchanged, non-Hyperliquid costs) is the benchmark/diversifier. 45 CPCV splits per config (label horizon 6 trading days = 8 calendar days, embargo 30 days), annualisation 252, trial count N = 1218. Date 2026-11-30.

PBO across the 2 configs (CSCV on the common-date daily net series, 2488 days): 0.501 (12870 combos).

### Layer B basket11 (traded)

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | 0.707 |
| share of splits Sharpe > 0 | 0.844 |
| PBO (12870 combos) | 0.501 |
| DSR (N=1218) | 0.1429 (SR/yr 0.70, SR0/period 0.0652) |
| SPA vs BTC buy-and-hold | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| SPA vs 60/40 BTC/GLD | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| bootstrap Sharpe p5 / median | 0.18 / 0.70 |
| bootstrap max DD median / p95 | 0.070 / 0.121 |
| P(losing year) | 0.259 |
| median split Sharpe, costs_x2 | 0.579 |
| median split Sharpe, delay_plus_1 | 0.814 |

| rule | result |
|---|---|
| rule1 | PASS |
| rule2 | PASS |
| rule3 | FAIL |
| rule4 | PASS |
| rule5 | PASS |
| all rules | FAIL |

Context: sample 2016-12-30..2026-11-24 (2583 rows), full-sample Sharpe 0.70, positive splits 38/45. SPA benchmark overlap: BTC from 2016-12-30.

### Layer B etf20 (benchmark/diversifier)

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | 0.333 |
| share of splits Sharpe > 0 | 0.933 |
| PBO (12870 combos) | 0.501 |
| DSR (N=1218) | 0.0422 (SR/yr 0.36, SR0/period 0.0480) |
| SPA vs BTC buy-and-hold | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| SPA vs 60/40 BTC/GLD | p_consistent 1.0000 (lower 1.0000, upper 1.0000) |
| bootstrap Sharpe p5 / median | 0.03 / 0.36 |
| bootstrap max DD median / p95 | 0.125 / 0.215 |
| P(losing year) | 0.346 |
| median split Sharpe, costs_x2 | 0.275 |
| median split Sharpe, delay_plus_1 | 0.329 |

| rule | result |
|---|---|
| rule1 | PASS |
| rule2 | PASS |
| rule3 | FAIL |
| rule4 | PASS |
| rule5 | PASS |
| all rules | FAIL |

Context: sample 2008-01-02..2026-11-23 (4754 rows), full-sample Sharpe 0.36, positive splits 42/45. SPA benchmark overlap: BTC from 2016-01-04.

Notes: split Sharpes are computed on each split's test rows of the single full-history net (no model is fitted, as in Layer D). etf20 decision weights = tsmom weights placed at the last trading day of each month (decide at close, fill next close). For etf20, BTC/60-40 benchmarks exist only from 2016 (SPA uses the overlap).

Wall time: 7s
