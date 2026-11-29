# Brief: T3.1–T3.5 build — sonnet (Layer C pipeline; Opus runs the full job afterwards)

**Mission (1 line):** Honestly validated fake-money risk-on/risk-off model + credible automated X account + clean business plan.
**How this serves it:** Layer C is the alt-pool cross-sectional sleeve (report §4). You build the pipeline, tests and a small smoke run; the orchestrator launches the long full run.

## Read first (binding)
`prereg/PREREG_2026-12.md` §1, §2 "Layer C", §4; `DECISIONS.md` D-012, D-019, D-025, D-026, D-027, D-028; `CLAUDE.md` conventions. Where this brief and those disagree, those win: stop and report.

## Build (new files only; commit per task, explicit-path staging, do not push)
Package `xsection/layer_c/` (`__init__.py` + modules):

### T3.1 `data.py` + `target.py` — commit `T3.1: Layer C data loading and residualized ranked target`
- `load_panel()` → hourly frames C (close), H (high), L (low), QV (quote $ volume) for all `data/bars/*.parquet` crypto symbols (reuse `factors.v2_backtest.rwa_symbols()` for the isRwa exclusion and the same filename→symbol rule as `factors.v2_backtest.load`). Index = bar open time (naive UTC). Only closed bars exist on disk already.
- `universe(C, QV)` → boolean frame = `factors.v2_backtest.pit_universe(C, QV, 30)` (top-30 by trailing 30d $ volume, ≥ 60 days listed).
- `funding_panel(index, cols)` per D-028(2): Hyperliquid hourly rates from `data/funding/*.parquet` (column fundingRate, file stem = symbol) where present; else Bitget `data/funding_bitget/*.parquet` rate ÷ 8, forward-filled at most 8 hours; else NaN. Hyperliquid takes precedence per timestamp where both exist.
- `target(C, uni, h)`: decision at label t (bar close = t + 1h); fill at close of bar t+1; exit h hours later. fwd = log C.shift(-(h+1)) − log C.shift(-1). Within the universe at t: residual = fwd − mean(fwd over universe members at t); target = cross-sectional percentile rank of residual − 0.5 (range −0.5..0.5). Also return the raw residual (for the alpha slope, D-025) and fwd.
Tests (synthetic): target at t uses only closes at t+1 and t+1+h; residuals sum to 0 per timestamp over members; ranks within [−0.5, 0.5]; non-members are NaN.

### T3.2 `features.py` — commit `T3.2: Layer C frozen feature set`
Exactly the prereg §2 list, computed only from data at or before t: log returns over 1, 2, 3, 6, 12, 24, 48, 96, 168 h; realized vol (std of 1h log returns) 24 h and 168 h and vol24/vol168; 24 h high-low range = (max H − min L)/C over 24 h; dollar-volume z-score (log1p QV vs its 168 h mean/std); volume change = log(mean QV 6 h) − log(mean QV 48 h); Amihud 24 h = mean(|r1| / QV) over 24 h; funding level and its 24 h change; beta to pool over 336 h (cov with equal-weight universe return / var); hour-of-day sin and cos. For every feature except the hour terms: cross-sectional mean and deviation-from-mean among universe members at each t. Rolling windows use min_periods = 80% of the window. Output long frame (t, coin, features...) for universe members only.
Tests: the feature-name list equals the prereg list (+ `_xsmean`, `_xsdev` variants); a shift test proving no feature changes when future bars are altered.

### T3.3 `selection.py` — commit `T3.3: nested feature-stability selection`
`select_features(train_rows, feats, target_col)`: inside the given training rows only (D-012): 6 rolling walk-forward inner folds by time (split training timestamps into 7 contiguous chunks; fold j trains on chunks ≤ j, importance measured from that fit); LightGBM per D-028(4) (200 trees, deterministic). Keep features whose gain-importance rank is in the top half in ≥ 4 of 6 folds. Returns the list.
Tests: selection never receives test rows (assert on timestamps); deterministic (same input → same list); a planted informative feature is selected and pure-noise features mostly are not.

### T3.4 `models.py` — commit `T3.4: LightGBM, CatBoost and MLP with fixed hyperparameters`
Exactly D-028(3) hyperparameters, 5 seeds (0..4) each, train on subsampled rows (every 3rd hour, D-028(1)), target = ranked target. `fit_predict(model_name, seed, X_train, y_train, X_test) -> np.ndarray`. MLP: PyTorch CPU, `torch.manual_seed(seed)`, `torch.set_num_threads(4)`, loss 0.6·MSE + 0.4·(1 − Pearson) on each batch, Gaussian noise only in training. LightGBM `deterministic=True, force_row_wise=True, num_threads=4`.
Tests: LightGBM bit-identical predictions across two calls (D-019); CatBoost identical across two calls with the same seed; MLP identical across two calls with the same seed; MLP loss function value on a hand-made batch matches the formula.

### T3.5 `book.py` + `run.py` + `scripts/run_layer_c.py` — commit `T3.5: Layer C book, CPCV runner with checkpoint/resume, report card`
- `book.py` per D-025: rebalance grid = every h hours (labels t0, t0+h, …). Target weights ∝ cross-sectional z-score of the prediction among universe members, dollar-neutral, gross 1 (Σ positive = 0.5, Σ negative = −0.5). Alpha slope per split (D-029): split that split's training timestamps into the same 7 chunks as T3.3; fit the selection LightGBM (200 trees, D-028(4), selected features) on chunks 1–6 minus the last (h+1) hours before chunk 7 (purge); predict chunk 7; slope = OLS slope of chunk-7 raw residual on the cross-sectional z-score of those predictions. Never use in-sample predictions. No-trade band: for each asset, move from current to target weight only if slope × z_i × sign(Δw_i) > 0.0038; else keep the current weight. Assets leaving the universe go to 0 (that trade always happens).
- Period returns on the grid: R[t] = C[t+1h+h] / C[t+1h] − 1 (the 1-bar delay is inside R), and call `validation.stress.run_book(..., delay=0)`. "+1 extra bar" stress: recompute R with offset 2h (R2[t] = C[t+2h+h]/C[t+2h] − 1) and rerun. Costs: `validation.costs.CostModel` with every asset "hyperliquid", capital 100,000 (D-022), periods_per_year = 8760/h; sigma_daily = trailing 30-day std of daily returns; adv_usd = trailing 30-day mean daily QV; funding per period = sum of hourly funding over the holding window (NaN→0). Costs ×2 stress: `cost_multiplier=2`.
- `run.py`: for one horizon h: timestamps = hourly labels where target is defined; `validation.cpcv.cpcv_splits(timestamps, label_horizon=pd.Timedelta(hours=h+1))` (default embargo). For each split: select features (T3.3) on that split's train rows; for each model in (lgbm, catboost, mlp) and seed 0..4: fit on train rows (every 3rd hour), predict all test rows; **checkpoint** each prediction set to `data/layerC/h{h}/split{ii}_{model}_seed{s}.parquet` and the selected features to `data/layerC/h{h}/split{ii}_features.json`; skip work whose checkpoint exists (resume). Configs: `lgbm`, `catboost`, `mlp` (seed averages) and `blend` (equal mean of the three). Per config and split: book on that split's test rows → net Sharpe (annualised, ppy = 8760/h) → 45 split Sharpes; same for costs×2 and +1 bar.
- Final OOS series per config (D-028(6)): mean prediction over the 9 splits testing each timestamp → one book over the full history → daily net returns.
- Card per config: median split Sharpe, share > 0, rules 1–5 (prereg §4; rule 3 PBO from `validation.pbo.pbo` over the configs' daily net returns, all configs run so far for Layer C), DSR (`validation.dsr.deflated_sharpe` with `trial_count()` after appending), SPA p vs BTC buy-and-hold and 60/40 BTC/GLD (BTC daily from BTCUSDT bars at the grid hour, GLD from `cache/GLD.csv`; align on dates), bootstrap report (10,000 paths, mean block 21, ppy 365 on daily returns), mean IC.
- Before writing any card: append ONE row to the `## New trials` table of `prereg/TRIAL_LOG.md` (append-only): `| C-h{h} | <date> | Layer C alt-pool cross-section, h={h}h, LGBM/CatBoost/MLP/blend | PIT top-30 Bitget crypto perps hourly | 4 | <best median split Sharpe and its config> | <verdict> | reports/layerC_h{h}.md |`.
- Write `reports/layerC_h{h}.md` (cards + rule table + timing) and `reports/layerC_h{h}_splits.csv` (config, split, sharpe, sharpe_costx2, sharpe_delay1).
- `scripts/run_layer_c.py --h 24 [--splits a-b] [--seeds a-b] [--max-coins n] [--smoke]`: `--smoke` writes to `data/layerC_smoke/` and `reports/layerC_smoke.md`, appends nothing to TRIAL_LOG.
Tests: book is dollar-neutral with gross 1 before the band; band blocks a change whose alpha < 38 bps; period returns embed the 1h offset; checkpoint resume skips existing files (mock models).

## Acceptance (yours)
1. `python3 -m pytest -q` all pass (existing 95 + new), < 6 min.
2. Smoke run `python3 scripts/run_layer_c.py --h 24 --splits 0-1 --seeds 0-0 --smoke` completes in < 20 min on real data and writes `reports/layerC_smoke.md`; report per-fit timings (lgbm, catboost, mlp, selection) so the orchestrator can estimate the full run.
3. No TRIAL_LOG change from tests or smoke. Commits T3.1–T3.5 in order. No staged path under data/, cache/, paper/.

## Constraints
- Do NOT edit: prereg/PREREG_2026-12.md, DECISIONS.md, PLAN.md, CLAUDE.md, STATUS.md, validation/ (call it; if it has a bug, report it), factors/, connectors/, data files.
- Do NOT run the full 45-split job. Do not push. No network.
- No hyperparameter changes or tuning; no feature additions. If something in this brief can't be implemented as written, stop and report.

## Return format
Tests 1–3 PASS/FAIL (pytest summary; smoke timings per fit type and the smoke card's numbers); 5 commit hashes; deviations/ambiguities; one-line verdict; files created.
