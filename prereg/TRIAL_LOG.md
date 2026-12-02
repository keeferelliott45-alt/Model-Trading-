# TRIAL_LOG.md — append-only record of every experiment

Rules: append only, never edit or delete a row. One row per experiment family; `configs` = number of distinct configurations evaluated (feeds the Deflated Sharpe trial count). Results are out-of-sample unless marked IS.
Backfilled 2026-11-29 from `reports/`, `datastore/info.db` (hypotheses, ledger_tests) and git history. Costs before 2026-11-29 were 6–10 bps, not the 9.5 bps/fill now required.

| id | date | family | universe / data | configs | best result | verdict | source |
|---|---|---|---|---|---|---|---|
| H1 | 2026-11-26 | Price-only regime residual mean reversion (report's Phase 1) | 11-asset basket, daily | 33 | 3/33 p<0.05, all continuation | rejected | business-plan PDF; reports/phase2_report.md |
| H2 | 2026-11-26 | Residual grid 4 lookbacks × 6 horizons, BH/Bonferroni | 11-asset basket, daily | 261 | 16 raw sig (13 expected), 0 survive FDR | rejected | reports/grid_results.csv |
| H3 | 2026-11-26 | Deribit funding regressor + crowding filter (carry/funding) | BTC, ETH daily | 144 | 6 raw sig (7 expected), 0 survive | rejected | reports/phase3_funding_results.csv |
| E1 | 2026-11-26 | "After the move" event study × whale flow/MVRV/funding/sentiment/cycle | BTC, ETH daily | 111 | continuation candidate, 0 survive global FDR | rejected | reports/ledger.csv (E1) |
| E2 | 2026-11-26 | Per-asset walk-forward LightGBM, 280 macro/on-chain features | 10 assets daily | 20 | IC ~0 OOS | rejected | reports/ledger.csv (E2) |
| E3 | 2026-11-26 | Replication of shock continuation on 19 other coins (BTC-neutral) | alt coins daily | 9 | surge 20d +7.8% p=0.0001 (survivorship-biased) | candidate | reports/ledger.csv (E3) |
| E4 | 2026-11-26 | Tradable alt-shock long-alt/short-BTC | alt coins daily | 2 | positive, dominated by 2021/2024, 2025 negative | weak | README |
| E5 | 2026-11-26 | Regime splits of E4 (BTC>MA200, MVRV, F&G, etc.) | alt coins daily | 10 | edge only when BTC>MA200 | data-mined | README |
| E6 | 2026-11-26 | Pooled daily cross-sectional LightGBM + momentum/reversal baselines | 21 coins daily | 10 | IC ~0.006, Sharpe ~0 | rejected | datastore hypotheses H6 |
| E7 | 2026-11-26 | Pooled hourly cross-sectional LightGBM (G-Research style) | 27 Bitget perps hourly | 3 | IC 0.024 (6h, t=4.0), 0.035 (24h, t=3.3) — same-bar | real but thin | README |
| E7b | 2026-11-26 | Portfolio construction grid on E7 predictions | 27 perps | 72 | 2nd-half Sharpe 2.2, 1st-half 0.3 (selected from 72) | overfit risk | reports/hourly_portfolio_grid.csv |
| E8 | 2026-11-27 | BTC/ETH-only ablation (price/chain/cycle/deriv/sent/macro) | BTC, ETH daily | 42 | best perm p 0.07 | rejected | reports/btc_eth_ablation.csv |
| E9 | 2026-11-27 | Pooled daily basket model, 3 targets × 4 feature sets + per-asset | 11-asset basket | 280 | xs IC ~0; per-asset hits = chance | rejected | reports/basket_pooled_*.csv |
| E10 | 2026-11-27 | Pooled hourly basket model incl. stock/commodity perps | 17 perps | 3 | 6h IC 0.024 same-bar, gross ~0.5 bps | untradable | datastore H10 |
| E11 | 2026-11-27 | Review: 1-bar delay × beta target × 2 universes × 2 horizons | alt pool + basket | 16 | alt pool 24h survives delay (IC 0.035, t=3.4, Sharpe 1.5–1.8); all basket and 6h configs die | alt 24h only | reports/e11_review.csv |
| E12 | 2026-11-27 | Train on pool, trade only BTC/ETH | BTC, ETH | 3 | BTC IC 0.083 (t~2.1); ETH ~0; pair negative | weak | datastore H12 |
| E13 | 2026-11-27 | Blend: LGBM, Ridge, 5 factors; equal/ICIR/stack/vol-scaled | alt pool hourly | 12 | equal blend IC 0.055 (t=4.3), net ~0 at naive turnover | IC up, P&L flat | reports/e13_blend.csv |
| E14 | 2026-11-28 | Turnover-aware construction (top-k/score/hysteresis × EMA × partial) | alt pool hourly | 108 | factors-only + hysteresis + 25% partial Sharpe 1.58 (halves 1.82/1.30) — selected from 108 | selected (IS choice) | reports/e14_portfolio.csv |
| V2a | 2026-11-28 | Point-in-time universe (fixed, top-20/30/50) | perps hourly, isRwa excluded | 4 | top-30 Sharpe 1.93 (halves 1.89/1.97) | kept top-30 | reports/v2_validation_universe.csv |
| V2b | 2026-11-28 | Funding cost on last 89 days | top-30/50 | 2 | top-30 received +1.5 bps/day | kept top-30 | reports/v2_validation_funding.csv |
| V2c | 2026-11-28 | Long history 2018–2026, dead coins (CoinMetrics), 10 bps | top-20/30/50 by mcap | 3 | top-30 Sharpe 0.73, 6/8 yrs positive | realistic ~0.7 | reports/v2_validation_longhistory.csv |
| V2d | 2026-11-28 | Vol targeting (none/15/20/30%) | long history | 8 | same Sharpe, maxDD -58% → -28%/-36% | sizing only | reports/v2_voltarget.csv |
| V3 | 2026-11-28 | Factor IC diagnostics by year | long history | 6 | low-vol t=10.1 (8/8 yrs); momentum -1.8; trend -3.2 | diagnostic | reports/factor_ic_daily_longhistory.csv |
| V4 | 2026-11-28 | Signal set × dollar/beta-neutral, select 2018–22, holdout 2023–26 | long history | 6 | low-vol only 1.09/0.56; 5-factor 0.95/0.44; beta-neutral worse | low-vol slightly better | reports/v4_grid.csv |
| V4b | 2026-11-28 | 5-factor/low-vol mixes | long history | 3 | 50/50 Sharpe 0.85 | no gain | session log |
| TF1 | 2026-11-28 | Crypto factor rules on 60 US stocks/ETFs | daily 2016–2026 | 3 | Sharpe -0.49 / -0.53 / -0.17 | rejected | reports/tradfi_summary.csv |
| TF2 | 2026-11-28 | Cross-asset TSMOM (MOP 12-1m, 10% vol per asset) | 20 ETFs daily 2008–2026 | 1 | Sharpe 0.41 (halves 0.39/0.44), 14/19 yrs, maxDD -8% | kept (diversifier) | reports/tsmom_daily.csv |
| TF3 | 2026-11-28 | Crypto factors + TSMOM equal-risk mixes | 2019–2026 | 3 | 50/50 Sharpe 0.86, maxDD -13%, corr -0.03 | promising | session log |
| SIM | 2026-11-29 | 180- and 90-day replays of v3/v4 (descriptive, not a trial) | perps | 0 | v3 +27.9% (180d, IS); last 90d -2.2% | descriptive | reports/sim_last180.json |
| PT | 2026-11-27→29 | Live fake-money tracks v1/v3/v4/v5 | live | 0 | v1 one settled day; others unsettled | stopped by owner 2026-11-29 | paper/ |

**Total configurations logged: 1,178** (excludes SIM and PT). Use as the conservative trial count for DSR (D-OPEN-7).

Report errata (D-OPEN-3): no "pairs" test exists in this repo; the funding/carry test used Deribit, not Hyperliquid; the "-2% over 90 days" was a backtest replay, not a paper track.

## New trials (append below, newest last)
| id | date | family | universe / data | configs | best result | verdict | source |
|---|---|---|---|---|---|---|---|
| C-h24 | 2026-11-29 | Layer C alt-pool cross-section, h=24h, LGBM/CatBoost/MLP/blend | PIT top-30 Bitget crypto perps hourly | 4 | 0.40 median split Sharpe (mlp) | 0/4 configs pass rules 1-5 (PBO 0.19) | reports/layerC_h24.md |
| D-L | 2026-11-30 | Layer D factor blend via harness, prereg costs (reported only) | PIT top-30 Bitget crypto perps | 2 | median split Sharpe 5factor 0.32; lowvol_only 0.07 | reported only | reports/layerD.md |
| C-h12 | 2026-11-30 | Layer C alt-pool cross-section, h=12h, LGBM/CatBoost/MLP/blend | PIT top-30 Bitget crypto perps hourly | 4 | 0.00 median split Sharpe (blend) | 0/4 configs pass rules 1-5 (PBO 0.55) | reports/layerC_h12.md |
| C-h6 | 2026-11-30 | Layer C alt-pool cross-section, h=6h, LGBM/CatBoost/MLP/blend | PIT top-30 Bitget crypto perps hourly | 4 | 0.00 median split Sharpe (blend) | 0/4 configs pass rules 1-5 (PBO 0.52) | reports/layerC_h6.md |
| A | 2026-11-30 | Layer A regime p_t (HMM-2, HMM-3, logistic), scaled vs unscaled 9-name basket | daily 2021-05.. | 3 | median split Sharpe of scaled-minus-unscaled: hmm2 -0.80; hmm3 -0.87; logit -0.83 | 0/3 configs pass rules 1-5 (PBO 0.47) | reports/layerA.md |
| B | 2026-11-30 | Layer B trend 1/3/6/12m, equal vol, weekly + 25% hysteresis; 20-ETF benchmark | 11-asset basket daily; 20 ETFs | 2 | median split Sharpe basket11 0.71; etf20 0.33 | 0/2 configs pass rules 1-5 (PBO 0.50) | reports/layerB.md |
| A-fix | 2026-11-30 | Layer A logistic with prereg label (equal-weight 11-asset basket fwd 20d > 0), D-035 | daily 2021-05.. | 1 | logit_prereg median split Sharpe -0.88 | fails rules 1-5 (PBO 0.42, 4 configs) | reports/layerA.md |
| V2-H9 | 2026-12-01 | Competition-model leaderboard (LightGBM, MLP, GRU+online, bounded Kelly, reversal, Layer B trend), monthly rebalance, 1-month target | 9-asset v2 basket daily (BTC, ETH, CRWV, AMD, AVGO, CEG, GLD, SLV, IREN) | 6 | median split Sharpe trend 0.81, reversal -0.59, kelly 1.20, lgbm -0.18, mlp -0.23, gru -0.18 | 2/6 contestants pass rules 1-5 (PBO 0.00); best kelly; research only (D-037) | reports/v2_h9_leaderboard.md |
| V2-H8 | 2026-12-01 | Short-side risk control (coin listed >= 180d, top-20 by 30d dollar volume among PIT universe, 5% per-short cap of gross), with/without, on Layer D 5-factor and Layer C h24 MLP books | PIT top-30 Bitget crypto perps | 4 | D median split Sharpe without 0.32 / with 0.09; C median split Sharpe without 0.16 / with 1.00 | filter improves median split Sharpe on 1/2 books; research only (D-037) | reports/v2_h8.md |
| V2-H7 | 2026-12-01 | Hull-style bounded-Kelly sizing (k in {0.5,1}, s in {50,100} fit on train) of the 50/50 risk-weighted Layer B (v2 basket) + Layer D 5-factor book vs plain 10% vol-target book | 9-asset v2 basket + PIT top-30 crypto perps, business-day | 2 | plain median split Sharpe 0.63; kelly median split Sharpe 0.57 | 0/2 configs pass v1 section 4 rules; PBO 0.68; research only (D-037) | reports/v2_h7.md |
| V2-H3 | 2026-12-01 | On-chain block for Layer A: 8 frozen inputs + BTC exchange net-flow 7d z-score + BTC MVRV z-score (CoinMetrics community), HMM-2, HMM-3, logistic (prereg label, 9-asset v2 basket), scaled vs unscaled 7-name risk-on basket | daily 2021-05.. | 3 | median split Sharpe of scaled-minus-unscaled: hmm2 -0.50; hmm3 -0.84; logit -0.63 | 0/3 configs pass v1 section 4 rules (PBO 0.76); research only (D-037) | reports/v2_h3.md |
| C-h168 | 2026-12-01 | Layer C alt-pool cross-section, h=168h, LGBM/CatBoost/MLP/blend | PIT top-30 Bitget crypto perps hourly | 4 | 0.29 median split Sharpe (mlp) | 0/4 configs pass rules 1-5 (PBO 0.20) | reports/layerC_h168.md |
| V3-H10 | 2026-12-02 | Macro context layer: rules (GPR/EPU/VIX/DFII10/DXY/FOMC) and logit with event flags, c x 10%-vol weekly book standalone | 9-asset v2 basket daily (BTC, ETH, CRWV, AMD, AVGO, CEG, GLD, SLV, IREN) | 2 | median split Sharpe rules 0.37, logit 0.56 | 0/2 configs pass rules 1-5 (PBO 0.67); research only (D-037) | reports/v3_h10.md |
| V3-H11 | 2026-12-02 | Quant layer: Layer B trend (weekly, 25% hysteresis, 10% vol) + positioning veto (COT, FINRA days-to-cover, funding z), raw vs residual-return trend | 9-asset v2 basket daily (BTC, ETH, CRWV, AMD, AVGO, CEG, GLD, SLV, IREN) | 2 | median split Sharpe raw 1.07, resid 0.87 | 2/2 configs pass rules 1-5 (PBO 0.35); research only (D-037) | reports/v3_h11.md |
| V3-H12 | 2026-12-02 | Confluence gate: H11 quant book held only when it agrees with the H10 macro context (strict, soft), 2 x sigma_20d x sqrt(5) stop; quant and macro config chosen inside each split on train rows | 9-asset v2 basket daily (BTC, ETH, CRWV, AMD, AVGO, CEG, GLD, SLV, IREN) | 2 | median split Sharpe strict 0.29, soft 1.20 | 2/2 configs pass rules 1-5 (PBO 0.00); research only (D-037) | reports/v3_h12.md |

_T0.2 verification 2026-11-29: all experiment commits 33429e0..4387004 map to rows above; the funding-feature option (48b2db8) was never run, so it is not a trial. Total stays 1,178._

_Path note 2026-11-29 (D-015, T1.2): sources cited above moved. data_connectors/ → connectors/sources/; collectors/ → connectors/collectors/; store/ → connectors/store/; backtest/grid.py, signals/regime.py, scripts/run_backtest.py, scripts/run_phase3.py → research/archive/; research/tsmom.py → trend/; research/{portfolio_core,v2_backtest,v2_daily_backtest,v4_daily,factor_diag,portfolio}.py → factors/; research/{hourly,blend,review_e11,btc_eth_from_pool}.py → xsection/; scripts/{paper_trade,paper_trade_v2,paper_trade_v3,paper_tsmom,live_signals}.py → paper/. reports/ files did not move._

_Note 2026-11-29 (D-031): the C-h24 row above was written before flat (no-trade) splits were counted as Sharpe 0. Corrected per-config results over all 45 splits: mlp median 0.158, 25/45 positive; blend 0.053, 23/45; lgbm 0.000, 21/45; catboost -0.057, 19/45. Verdict unchanged: 0/4 pass rules 1-5. No new configurations (trial count unchanged)._

_Note 2026-12-01 (D-040): the C-h24, C-h12, C-h6 and V2-H8 Layer C rows ran on a book whose long and short gross exceeded the registered 0.5 per side (mean short gross about 2 at h24). Rerun from cached predictions with per-side gross capped at 0.5: h24 median split Sharpe lgbm -0.374, catboost -0.326, mlp -0.132, blend -0.320; h12 and h6 medians stay 0.000; PBO over the 12 configs 0.65; V2-H8 C without -0.132 / with 0.734. Still 0/12 configs pass rules 1-5. No new configurations (trial count unchanged). See reports/layerC_D040_corrected.md._

_Note 2026-12-02 (D-046 correction, D-050): the V3-H10, V3-H11 and V3-H12 rows (6 configs) were designed by the orchestrator. The owner approved the macro/quant/gate concepts by name only and never saw or named the configs, thresholds or stop rule before they ran. They are self-designed, not owner-approved. Trial count unchanged (1,244)._
