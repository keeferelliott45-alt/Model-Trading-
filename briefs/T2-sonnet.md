# Brief: T2.1–T2.8 — sonnet (validation harness)

**Mission (1 line):** Honestly validated fake-money risk-on/risk-off model + credible automated X account + clean business plan.
**How this serves it:** one shared harness every layer must pass through (prereg §1, report §3). If the harness is wrong, every later verdict is wrong, so each piece is unit-tested against known answers.

## Task
Repo `/home/user/model-trading-`, branch main. Build package `validation/` with the modules below, each with tests in `tests/validation/`. One commit per task (T2.1 … T2.8), message `T2.x: <what>`, ending with
`Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`
`Claude-Session: https://claude.ai/code/session_01Dc2tFoq8hnCPCp2KfbK924`
Stage files with explicit paths only. Do not push. numpy/pandas/scipy only (no new dependencies). Every random routine takes a `seed` and is deterministic.

Conventions: returns are simple per-period returns; a weight decided at row t earns the return realised over (t, t+1]. Sharpe = mean/std × sqrt(periods_per_year) (std ddof=1); "per-period Sharpe" = mean/std without annualisation.

### T2.1 `validation/cpcv.py`
`cpcv_splits(timestamps, label_horizon, n_groups=10, k_test=2, embargo=None) -> list[Split]`
- `timestamps`: sorted unique pd.DatetimeIndex (a panel maps its rows to these timestamps). Groups = 10 contiguous, near-equal blocks of timestamps.
- Every combination of 2 test groups → 45 splits. `Split` (dataclass): `train_idx`, `test_idx` (np.ndarray of positions into timestamps), `test_groups` (tuple).
- Purge: drop train position i if its label window [t_i, t_i + label_horizon] intersects any test group's [first, last + label_horizon]... precisely: drop i if t_i <= test_last and t_i + label_horizon >= test_first, for each test group.
- Embargo: after each test group, also drop train positions with test_last < t_i <= test_last + embargo. Default embargo = max(pd.Timedelta(days=1), 0.01 × (timestamps[-1] − timestamps[0])). Caller passes `embargo=pd.Timedelta(days=30)` for monthly-lookback labels.
- `cpcv_paths(splits, n_groups=10, k_test=2) -> list[list[(group, split_index)]]`: the C(10,2)·2/10 = 9 backtest paths; each path uses every group exactly once, each (group, split) pair used once overall.
Tests: 45 splits; no train/test overlap; purge rule holds for random horizons; embargo rule holds; each timestamp appears in test_idx of exactly 9 splits (= k·C(N,k)/N); 9 paths each covering all 10 groups.

### T2.2 `validation/dsr.py`
- `trial_count(trial_log="prereg/TRIAL_LOG.md") -> int`: 1,199 + number of table rows appended under the heading "## New trials" (sum of their `configs` column). Must never return < 1,199.
- `psr(returns, sr_benchmark=0.0) -> float`: Probabilistic Sharpe Ratio on per-period Sharpe: Φ((SR − SR*)·sqrt(T−1) / sqrt(1 − γ3·SR + (γ4−1)/4·SR²)), γ3 = skewness, γ4 = kurtosis (non-excess).
- `expected_max_sr(n_trials, var_sr) -> float`: sqrt(var_sr)·((1−γ)·Φ⁻¹(1−1/N) + γ·Φ⁻¹(1−1/(N·e))), γ = Euler–Mascheroni 0.5772156649.
- `deflated_sharpe(returns, n_trials, var_sr=None) -> dict`: if var_sr is None use the null variance of the per-period Sharpe estimator 1/(T−1) (D-021). Returns {"dsr", "sr_per_period", "sr_annual" (needs periods_per_year arg, default 365), "sr0", "n_trials", "T"}.
Tests: reference case hand-computed in the test (fixed small series) to 1e-6; dsr decreases as n_trials grows; trial_count on a temp file with no new rows = 1,199, with one appended row of 12 configs = 1,211.

### T2.3 `validation/pbo.py`
`pbo(returns_matrix: pd.DataFrame (T × K configs), n_blocks=16) -> dict`: CSCV (Bailey, Borwein, López de Prado, Zhu 2017). Split rows into 16 contiguous equal blocks (drop the remainder rows at the start), all C(16,8)=12,870 IS/OOS halves; IS-best config by Sharpe; ω = its OOS relative rank in (0,1) using rank/(K+1); λ = ln(ω/(1−ω)); PBO = mean(λ ≤ 0). Return {"pbo", "n_combinations", "lambda_median", "is_best_oos_sharpe_median"}.
Tests: 10 i.i.d. noise configs (T=1600) → PBO in [0.35, 0.65]; 1 config with planted edge (per-period Sharpe ≈ 0.1) + 9 noise → PBO < 0.1.

### T2.5 `validation/bootstrap.py` (before T2.4; SPA reuses its index generator)
- `stationary_indices(n, n_paths, mean_block=21, seed=0) -> np.ndarray (n_paths × n)` (Politis & Romano: new block start with prob 1/mean_block, otherwise next index, wrapping).
- `bootstrap_report(returns, n_paths=10_000, mean_block=21, periods_per_year=365, seed=0) -> dict`: Sharpe distribution (5th pct, median), max drawdown distribution (median, 95th pct; drawdown on cumulative simple returns), P(losing year) = mean over paths of the share of non-overlapping periods_per_year-length chunks with negative compounded return.
Tests: deterministic for a seed; empirical mean block length within ±10% of 21; for an i.i.d. normal series the bootstrap Sharpe median is within 2 standard errors of the sample Sharpe.

### T2.4 `validation/spa.py`
`spa_test(strategy_returns: pd.DataFrame (T × K) or Series, benchmark_returns: pd.Series, n_boot=10_000, mean_block=21, seed=0) -> dict`: Hansen (2005) SPA on d_k,t = r_k,t − b_t; studentised statistic with Newey-West-free bootstrap variance; consistent p-value (Hansen's threshold recentring) plus lower and upper p-values. Return {"p_consistent", "p_lower", "p_upper", "stat"}. Also `benchmark_btc(btc_returns)` (identity) and `benchmark_60_40(btc, gld)` = 0.6·btc + 0.4·gld rebalanced daily.
Tests: noise strategy vs noise benchmark → p_consistent > 0.1; planted alpha (mean excess 0.1 per-period std) → p < 0.05.

### T2.7 `validation/costs.py`
`CostModel(venue: dict[asset → "hyperliquid"|"other"], capital=100_000, fee_bps={"hyperliquid": 9.5, "other": 5.0}, borrow_annual={"CRWV": 0.03, default 0.005}, slippage_Y=1.0, periods_per_year=365)` (D-012, D-014, D-022).
`.costs(weights, prev_weights_from_shift, sigma_daily, adv_usd, funding=None) -> pd.DataFrame` per period with columns fee, slippage, funding, borrow, total (all as fraction of capital):
- fee = Σ |Δw| × fee_bps/1e4 per asset by venue;
- slippage = Σ |Δw| × Y × σ_daily × sqrt(|Δw|·capital / ADV);
- funding (hyperliquid only, if a per-period funding-rate frame is given) = Σ w × funding_rate (longs pay positive rates);
- borrow (other only) = Σ max(−w, 0) × borrow_annual / periods_per_year.
`multiplier` arg scales all components (for the ×2 stress).
Tests: each component on a 3-asset, 3-period toy hand-computed to 1e-9.

### T2.6 `validation/stress.py`
- `run_book(weights, asset_returns, cost_model, sigma_daily, adv_usd, funding=None, delay=1, cost_multiplier=1.0, spread_mult=None) -> pd.DataFrame` (gross, costs, net): weights decided at t are applied with `delay` bars of lag (delay=1 → position from t+1); `spread_mult` = optional per-period Series multiplying the fee component.
- `stress_suite(...) -> pd.DataFrame` rows: base, costs×2, delay+1, carve_2018 (2018-01-01..2018-12-31), carve_mar2020 (2020-02-15..2020-04-30), carve_2022 (2022-05-01..2022-12-31), carve_2024 (2024-01-01..2024-12-31), spreads×3 when `dvol` > its 90th percentile (fee component ×3 on those periods); columns: sharpe, ann_return, max_dd, n_periods (carve-outs = metrics computed on that window only; NaN if no data).
Tests: delay shifts exposure by exactly one bar; cost×2 doubles total costs exactly; carve-out windows use exactly those dates; spreads×3 triples fees only on high-DVOL periods.

### T2.8 `validation/report_card.py` + synthetic acceptance
- `split_sharpes(net: pd.Series, splits, timestamps, periods_per_year)`: Sharpe of `net` on each split's test positions (45 values).
- `report_card(net, configs, splits, timestamps, benchmarks: dict[name → Series], n_trials, periods_per_year, stressed: dict[name → Series] | None) -> dict`: median split Sharpe, share of splits with Sharpe > 0, PBO on `configs`, DSR at n_trials, SPA p vs each benchmark, bootstrap report, and the prereg §4 rule booleans (rule1 median > 0, rule2 share ≥ 0.60, rule3 PBO ≤ 0.4, rule4/rule5 median split Sharpe of stressed["costs_x2"] / stressed["delay_plus_1"] > 0 when provided), plus `to_markdown(card)`.
- `scripts/harness_acceptance.py` (deterministic, < 3 min): synthetic daily panel, 2,000 days × 20 assets, seed 7. Planted edge: signal s ~ N(0,1) known at t, next-period return = 0.003·s + N(0, 0.02); book = long top 5 / short bottom 5 by s (±0.1 each), costs via CostModel all "hyperliquid", σ_daily 0.02, ADV 1e9. Noise: same with coefficient 0. Configs for PBO: edge case = the true book + 9 books on independent noise signals; noise case = 10 noise books. Benchmarks: synthetic "btc" = equal-weight panel return; "60_40" = 0.6·btc + 0.4·N(0,0.01). Stressed series via stress.run_book (costs×2, delay+1). Writes `reports/harness_acceptance.md` with both cards.
- Acceptance (asserted in `tests/validation/test_acceptance.py`, which runs the same function with a smaller panel if needed for speed but the script uses the full one): planted edge → rule1–5 all True, SPA p_consistent < 0.05 vs both benchmarks, DSR ≥ 0.95 at n_trials = 1. Pure noise → DSR < 0.95 at n_trials = 1,199, PBO in [0.3, 0.7], SPA p_consistent > 0.1. Synthetic tests are not strategy trials: do NOT append anything to TRIAL_LOG.

## Acceptance test (whole batch)
1. `python3 -m pytest -q` from the repo root: everything passes (existing 57 + new), total < 5 min.
2. `python3 scripts/harness_acceptance.py` exits 0 and writes `reports/harness_acceptance.md` showing PASS for the planted edge and REJECT for noise per the T2.8 criteria.
3. Exactly one commit per task, T2.1, T2.2, T2.3, T2.5, T2.4, T2.7, T2.6, T2.8 (8 commits), in that order.
4. No staged path under data/, cache/, paper/, prereg/; no edits to existing non-test files except creating new ones.

## Constraints
- Do NOT touch: data/, cache/, paper/, prereg/, PLAN.md, DECISIONS.md, CLAUDE.md, STATUS.md, connectors/, factors/, trend/, xsection/, research/, stack/.
- No network. No real data. Do not push.
- If a spec detail above is ambiguous, choose the textbook definition, note it in the module docstring (one line) and in your return.
- If a test cannot be made to pass without changing a threshold in this brief, do NOT change the threshold: report it as a FAIL with the numbers.

## First action
Re-read this brief. Restate mission, task and acceptance test. List how you will verify. Then work.

## Last action
Run acceptance tests 1–4.

## Return format
- Tests 1–4 PASS/FAIL (+ pytest summary line, and the key numbers from reports/harness_acceptance.md for both cases)
- 8 commit hashes
- Any ambiguity choices made
- One-line verdict
- Files created
