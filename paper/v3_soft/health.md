# V3-H12 soft paper track: health

Breakage checks only. A pass does not show an edge; no component has passed the pre-registered validation (D-012, D-037). Fake money only.

Latest run: 2026-12-02 | decision bar 2026-12-01 | code a76616ac8450 | overall **PASS**

| check | result | detail |
|---|---|---|
| live weights = backtest-function weights (all rows, tol 1e-9) | PASS | max |diff| 0.00e+00; partial-week hold diff 0.00e+00 |
| no NaN (weights, ledger fields) | PASS | 0 NaN in the ledger / today's weights, 0 in the weight history |
| trading costs within 3x the backtest median | PASS | trade cost per unit turnover: forward median 5.46 bps vs backtest median 5.31 bps (7 forward trades, 2357 backtest trades), limit 3x |
| carry (funding + borrow) within 3x the backtest median | PASS | no settled rows yet |

Stored decisions that today's re-simulation would change (restated, informational): 0

Data warnings: 
- data gap: no provider bar for BTC on 2026-12-01; last close carried forward (calendar ffill)
- data gap: no provider bar for ETH on 2026-12-01; last close carried forward (calendar ffill)

## History

| run date | decision bar | result | code |
|---|---|---|---|
| 2026-12-02 | 2026-12-01 | PASS | a76616ac8450 |
