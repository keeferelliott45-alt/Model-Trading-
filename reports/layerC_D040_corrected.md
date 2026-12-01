# Layer C D-040 corrected book (per-side gross cap)

Research only. No component has passed validation (D-037).

Date 2026-12-01. D-040 bug fix: after the 38 bps band step each side is scaled down proportionally so long gross <= 0.5 and short gross <= 0.5 (never up, never flipped; the scaled weights are the held state). Same cached per-split predictions (`data/layerC/h{24,12,6}/`), no retraining, same metrics as the original reports (D-031: flat splits count as Sharpe 0; rule 3 as in the original runner, PBO <= 0.4). No TRIAL_LOG rows (bug-fix rerun of existing configs). Trial count N = 1231 unchanged. `old` = cap_sides=False, reproduces the cached original final OOS series to < 1e-9.

PBO over the 12 configs: old 0.521, corrected 0.650 (12870 combos).

| h | config | version | median split Sharpe | positive /45 | costs x2 | +1 bar | mean long gross | mean short gross | rules 1-5 |
|---|---|---|---|---|---|---|---|---|---|
| 24 | lgbm | old | 0.000 | 21 | -0.158 | -0.083 | 0.832 | 1.971 | FAIL |
| 24 | lgbm | new | -0.374 | 13 | -0.995 | -0.393 | 0.454 | 0.492 | FAIL |
| 24 | catboost | old | -0.057 | 19 | -0.134 | -0.143 | 0.807 | 2.018 | FAIL |
| 24 | catboost | new | -0.326 | 17 | -0.550 | -0.433 | 0.450 | 0.486 | FAIL |
| 24 | mlp | old | 0.158 | 25 | 0.012 | 0.136 | 0.584 | 2.156 | FAIL |
| 24 | mlp | new | -0.132 | 19 | -0.538 | -0.084 | 0.431 | 0.493 | FAIL |
| 24 | blend | old | 0.053 | 23 | 0.000 | 0.007 | 0.662 | 2.115 | FAIL |
| 24 | blend | new | -0.320 | 17 | -0.630 | -0.270 | 0.438 | 0.494 | FAIL |
| 12 | lgbm | old | 0.000 | 15 | 0.000 | 0.000 | 0.377 | 1.377 | FAIL |
| 12 | lgbm | new | 0.000 | 12 | 0.000 | 0.000 | 0.304 | 0.319 | FAIL |
| 12 | catboost | old | 0.000 | 13 | 0.000 | 0.000 | 0.169 | 1.265 | FAIL |
| 12 | catboost | new | 0.000 | 10 | 0.000 | 0.000 | 0.169 | 0.329 | FAIL |
| 12 | mlp | old | 0.000 | 14 | 0.000 | 0.000 | 0.130 | 1.185 | FAIL |
| 12 | mlp | new | 0.000 | 11 | 0.000 | 0.000 | 0.130 | 0.319 | FAIL |
| 12 | blend | old | 0.000 | 15 | 0.000 | 0.000 | 0.132 | 1.334 | FAIL |
| 12 | blend | new | 0.000 | 11 | 0.000 | 0.000 | 0.132 | 0.336 | FAIL |
| 6 | lgbm | old | 0.000 | 3 | 0.000 | 0.000 | 0.000 | 0.000 | FAIL |
| 6 | lgbm | new | 0.000 | 3 | 0.000 | 0.000 | 0.000 | 0.000 | FAIL |
| 6 | catboost | old | 0.000 | 2 | 0.000 | 0.000 | 0.000 | 0.000 | FAIL |
| 6 | catboost | new | 0.000 | 3 | 0.000 | 0.000 | 0.000 | 0.000 | FAIL |
| 6 | mlp | old | 0.000 | 0 | 0.000 | 0.000 | 0.000 | 0.000 | FAIL |
| 6 | mlp | new | 0.000 | 0 | 0.000 | 0.000 | 0.000 | 0.000 | FAIL |
| 6 | blend | old | 0.000 | 1 | 0.000 | 0.000 | 0.000 | 0.000 | FAIL |
| 6 | blend | new | 0.000 | 1 | 0.000 | 0.000 | 0.000 | 0.000 | FAIL |

Configs passing rules 1-5 (of 12): old 0, corrected 0.

## V2-H8 on Layer C (h24 MLP), short filter without / with

| book | version | median split Sharpe | positive /45 | costs x2 | +1 bar | mean long gross | mean short gross | DSR | SR/yr |
|---|---|---|---|---|---|---|---|---|---|
| without | old | 0.158 | 25 | 0.012 | 0.136 | 0.584 | 2.156 | 0.0116 | 0.69 |
| with | old | 1.004 | 33 | 0.863 | 0.959 | 0.584 | 1.237 | 0.0588 | 1.15 |
| without | new | -0.132 | 19 | -0.538 | -0.084 | 0.431 | 0.493 | 0.0014 | 0.21 |
| with | new | 0.734 | 27 | 0.459 | 0.820 | 0.431 | 0.183 | 0.0109 | 0.66 |

`old` rows reproduce reports/v2_h8.md (without 0.158, with 1.00). DSR on the daily net series of the final OOS path.

Wall time: 489s
