# Brief: V2-H9 — sonnet

**Mission (1 line):** Honestly validated risk-on/risk-off model + credible automated X account + clean business plan.
**How this subtask serves it:** Ranks the published competition-winning methods head to head on the owner's basket, monthly, after costs.

## Task
Build `stack/leaderboard/` (package) + `scripts/run_v2_h9.py` and run it once. Six contestants, each producing daily target weights on the 9-asset v2 basket, rebalanced monthly (last business day of each month; weights held constant otherwise), with a 1-month (21 business day) forward target:
1. `lgbm` — G-Research style: LightGBM regressor (deterministic=True, num_threads=2, seed 0) on a pooled panel, target = cross-sectionally demeaned 21d forward return; features per asset per day: returns over 5/21/63/126/252d, 21d and 63d realized vol, 21d return / 21d vol, distance from 200d MA, plus each feature's cross-sectional mean and the asset's deviation from it.
2. `mlp` — DRW style: 3-layer MLP (torch, 64-32-16, SiLU, dropout 0.1, AdamW lr 1e-3 wd 1e-4, 50 epochs, seed 0) on the same features, loss 0.6·MSE + 0.4·(1 − Pearson) per batch, same target.
3. `gru` — Jane Street style: 1-layer GRU (hidden 32) + 2 linear layers over the last 63 daily feature vectors per asset, auxiliary heads for 5d and 10d forward returns (loss = main + 0.5·aux), AdamW lr 5e-4 wd 0.01, grad clip 1.0, seed 0; online variant: after each monthly rebalance, one AdamW step (lr 3e-4) on the newly matured labels only (labels whose 21d window fully closed before the decision date). Report the online variant as `gru`.
4. `kelly` — Hull bounded Kelly on an equal-weight long basket: per asset μ = trailing 252d mean daily return, σ² = trailing 63d variance; w = clip(1 + k·tanh(μ/(σ²·s)), 0, 2) / N, then vol-normalized to 10% annual portfolio target, smoothed new = 0.75·new + 0.25·prev. k, s chosen from the grid k∈{0.5,1}, s∈{50,100} on each split's TRAIN data only.
5. `reversal` — Hull 4th place (no ML): weight ∝ −(21d return) cross-sectionally ranked, demeaned, scaled to 10% vol, with a drawdown brake: halve gross when the book's trailing 63d drawdown exceeds 10%.
6. `trend` — our Layer B rule (trend/layer_b.trend_signal + ewma_vol + target_weights), but rebalanced monthly on the v2 basket.
ML contestants (1–3) map predictions to weights: rank-demean predictions across available assets, scale gross to 1, then scale to 10% ex-ante vol (60d EWMA covariance-free approx: sum of |w|·vol). Train inside CPCV: for each split fit on train folds only (purged + embargoed), predict test folds.

## Inputs
- `connectors/layerab.py` — `yf_panel(tickers)`, `to_bdays`, `period_returns`, `cost_context`, `HL`, `PPY=252`, `CAPITAL`. Add `BASKET_V2 = ["BTC","ETH","CRWV","AMD","AVGO","CEG","GLD","SLV","IREN"]` there (one line, nothing else in that file). Use `basket_panel(BASKET_V2)` if it handles arbitrary names; otherwise extend it minimally.
- `validation/` — cpcv_splits (N=10, k=2, label_horizon = 21 business days ≈ 31 calendar days, embargo 30 days), deflated_sharpe + trial_count, pbo (16 blocks over the 6 contestants' net series), bootstrap_report (block 21, 10,000 paths, periods_per_year=252), spa_test vs benchmark_btc and benchmark_60_40, stress_nets / run_book.
- `trend/layer_b.py`, `scripts/run_layer_b.py` — follow this runner's pattern exactly (split Sharpes, costs ×2, +1 day delay, report markdown, idempotent TRIAL_LOG append).
- `validation/costs.py` CostModel: pass `borrow_annual={"CRWV":0.03,"IREN":0.03,"default":0.005}` (D-038).

## Outputs
- `stack/leaderboard/{__init__,features,contestants,run}.py`
- `scripts/run_v2_h9.py`
- `reports/v2_h9_leaderboard.md`: table sorted by median CPCV split Sharpe: contestant · median split Sharpe · splits positive /45 · costs×2 median · +1 day median · mean monthly net return % · worst month % · max drawdown % · DSR (N = trial_count after append) · SPA p vs BTC · SPA p vs 60/40; plus rows for benchmarks (equal-weight buy-and-hold basket, 60/40 BTC/GLD) with Sharpe and monthly return; PBO over the 6; per-calendar-month net return table (last 24 months) for each contestant.
- `reports/v2_h9_monthly.csv` — month, contestant, net_return.
- `data/v2_h9/` — any caches/checkpoints (gitignored; never commit data/).
- tests: `tests/test_leaderboard.py` — no-lookahead test (features at t unchanged when future prices are altered), monthly rebalance holds weights constant intra-month, kelly weights within [0, 2/N] before vol scaling, one-step online update uses only matured labels.

## Acceptance test
- `python3 -m pytest -q` all pass (currently 136 + new).
- `python3 scripts/run_v2_h9.py` completes; report and csv exist; TRIAL_LOG has ONE new row id `V2-H9` with configs = 6 (append BEFORE writing the report, idempotent).
- Report numbers listed above for all 6 + 2 benchmarks.

## Report excerpts and numbers you need (do not go hunting)
> Prereg v1 §1 (carried into v2): decision at close t, fill at close t+1; CPCV N=10,k=2 (45 splits); purge = label horizon; embargo = max(1% of samples, 1 day), 30 days for monthly labels; stationary bootstrap 10,000 paths block 21; stress: costs ×2, +1 bar delay. Costs D-012/D-014/D-022: Hyperliquid (BTC, ETH) 9.5 bps/fill + funding + sqrt slippage Y=1 on a $100k book; others 5 bps + slippage + borrow. DSR trial count never reduced. Pass rules (v1 §4): median split Sharpe > 0, ≥ 60% splits positive (27/45), PBO < 0.5, survives costs ×2 and +1 day, DSR ≥ 0.95 for the portfolio gate. D-037: nothing here can be called validated; say so in the report header.
> IREN, CRWV are short histories (CRWV listed 2025-03); assets join when they have 252 days of data; no backfill.

## Constraints
- Do NOT touch: prereg/PREREG_*.md, DECISIONS.md, PLAN.md, STATUS.md, regime/, xsection/, factors/, paper/, bot/, existing reports.
- No tuning after seeing results. One run. If the run crashes, fix the bug and rerun; log the fix in your return.
- Budget: ≤ 90 min wall clock for the run; 2 threads; torch CPU. Checkpoint per contestant under data/v2_h9/ so a restart resumes.
- Commit per step, message prefix `V2-H9:`. Do not push; the orchestrator pushes after review.
- Fake money only. No keys, no orders.

## First action
Re-read this brief. Restate mission, task and acceptance test. List how you will verify. Then work.

## Last action
Self-check against the acceptance test.

## Return format
- The leaderboard table (numbers above)
- One-line verdict per contestant: PASS / FAIL per v1 §4 rules + why
- Files changed; commits
