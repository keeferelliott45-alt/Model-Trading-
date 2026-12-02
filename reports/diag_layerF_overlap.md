# Layer F overlap diagnostic (D-051)

Research only. No component has passed validation (D-037). Diagnostic only: no returns computed, no trial, N unchanged at 1,244.
Logit c is fitted on all evaluation rows (in-sample), so its overlap is descriptive.

## Event counts and level overlap

- eval rows: 2016-12-21..2026-11-25 (2591 rows, 10.3 y)
- E2 GPR-shock episodes / active rows: 121 / 974
- E3 VIX/VIX3M>1 episodes / active rows: 59 / 201
- E1 FOMC/CPI/NFP: identical to H10 ev_fomc/ev_cpi/ev_nfp inputs (overlap 100% by construction); earnings not run (EDGAR contact pending)
- corr(gpr_shock, gpr_z): 0.36
- corr(vix_inv, vix_z): 0.63
- share of vix_inv days with vix_z > 1: 89%
- share of gpr_shock days with gpr_z > 1: 34%

## Per-asset overlap of f (E2+E3) with H10 context c

| asset | H10 cfg | rows | F-active rows | F-active % | corr(f,c) | same sign % | opposite % | c=0 (new info) % |
|---|---|---|---|---|---|---|---|---|
| BTC | rules | 2587 | 1093 | 42.2 | 0.13 | 35.5 | 19.7 | 44.8 |
| BTC | logit | 2587 | 1093 | 42.2 | -0.17 | 0.0 | 40.4 | 59.6 |
| ETH | rules | 2103 | 859 | 40.8 | 0.14 | 35.9 | 19.8 | 44.4 |
| ETH | logit | 2103 | 859 | 40.8 | -0.14 | 0.0 | 36.9 | 63.1 |
| CRWV | rules | 177 | 43 | 24.3 | 0.4 | 48.8 | 4.7 | 46.5 |
| CRWV | logit | 177 | 43 | 24.3 | -0.21 | 0.0 | 27.9 | 72.1 |
| AMD | rules | 2586 | 1092 | 42.2 | 0.13 | 35.4 | 21.1 | 43.5 |
| AMD | logit | 2586 | 1092 | 42.2 | -0.17 | 0.0 | 40.5 | 59.5 |
| AVGO | rules | 2586 | 1092 | 42.2 | 0.13 | 35.4 | 21.1 | 43.5 |
| AVGO | logit | 2586 | 1092 | 42.2 | -0.17 | 0.0 | 40.5 | 59.5 |
| CEG | rules | 1009 | 370 | 36.7 | 0.23 | 39.5 | 15.4 | 45.1 |
| CEG | logit | 1009 | 370 | 36.7 | -0.13 | 0.0 | 38.6 | 61.4 |
| GLD | rules | 2586 | 970 | 37.5 | 0.3 | 37.6 | 3.3 | 59.1 |
| GLD | logit | 2586 | 970 | 37.5 | -0.03 | 37.1 | 0.0 | 62.9 |
| SLV | rules | 2586 | 970 | 37.5 | 0.3 | 37.6 | 3.3 | 59.1 |
| SLV | logit | 2586 | 970 | 37.5 | -0.03 | 37.1 | 0.0 | 62.9 |
| IREN | rules | 1054 | 378 | 35.9 | 0.22 | 39.2 | 15.3 | 45.5 |
| IREN | logit | 1054 | 378 | 35.9 | -0.11 | 0.0 | 39.4 | 60.6 |
