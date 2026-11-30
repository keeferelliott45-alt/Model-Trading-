# Layer D report

**Layer D: reported only — excluded from pass/fail evidence (prereg §2).**

Configs: 5factor, lowvol_only. Daily decision stamps 714, 45 CPCV splits (label horizon 25 h), trial count N = 1205. Date 2026-11-30.

### Layer D 5factor (information only)

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | 0.321 |
| share of splits Sharpe > 0 | 0.667 |
| PBO (12870 combos) | 0.896 |
| DSR (N=1205) | 0.0012 (SR/yr 0.18, SR0/period 0.1239) |
| SPA vs BTC buy-and-hold | p_consistent 0.2711 (lower 0.2711, upper 0.2711) |
| SPA vs 60/40 BTC/GLD | p_consistent 0.3703 (lower 0.3703, upper 0.3703) |
| bootstrap Sharpe p5 / median | -0.95 / 0.18 |
| bootstrap max DD median / p95 | 0.531 / 0.791 |
| P(losing year) | 0.528 |
| median split Sharpe, costs_x2 | -0.365 |
| median split Sharpe, delay_plus_1 | 0.506 |

| rule | result |
|---|---|
| rule1 | PASS |
| rule2 | PASS |
| rule3 | FAIL |
| rule4 | FAIL |
| rule5 | PASS |
| all rules | FAIL |

### Layer D lowvol_only (information only)

| item | value |
|---|---|
| splits | 45 |
| median split Sharpe | 0.073 |
| share of splits Sharpe > 0 | 0.511 |
| PBO (12870 combos) | 0.896 |
| DSR (N=1205) | 0.0006 (SR/yr 0.03, SR0/period 0.1239) |
| SPA vs BTC buy-and-hold | p_consistent 0.3810 (lower 0.3810, upper 0.3810) |
| SPA vs 60/40 BTC/GLD | p_consistent 0.4648 (lower 0.4648, upper 0.4648) |
| bootstrap Sharpe p5 / median | -1.21 / 0.04 |
| bootstrap max DD median / p95 | 0.831 / 0.975 |
| P(losing year) | 0.623 |
| median split Sharpe, costs_x2 | -0.108 |
| median split Sharpe, delay_plus_1 | 0.191 |

| rule | result |
|---|---|
| rule1 | PASS |
| rule2 | FAIL |
| rule3 | FAIL |
| rule4 | FAIL |
| rule5 | PASS |
| all rules | FAIL |

Wall time: 16s
