# Brief: V2-H8 then V2-H7 — sonnet

**Mission (1 line):** Honestly validated risk-on/risk-off model + credible automated X account + clean business plan.
**How this subtask serves it:** Tests two registered v2 risk-control hypotheses from competition research (prereg/PREREG_v2.md rows V2-H8, V2-H7).

Do the two tasks in order. Each has its own commits, its own TRIAL_LOG row (appended BEFORE its report is written, idempotent), and its own report. One run each, no tuning after results.

## Task 1 — V2-H8 short-side risk control (2 configs: `without`, `with`)
Rule `with`: a coin may be shorted only if (a) its first bar in our data is ≥ 180 days before the decision time, and (b) it ranks in the top-20 by trailing 30-day dollar volume among the point-in-time universe at that decision time. Each short is capped at 5% of gross; weight removed by the filter or cap is NOT redistributed (book simply carries less short exposure). Longs unchanged. `without` = the existing book exactly.
Apply to:
- Layer D 5-factor book (`factors/layer_d.py`, `scripts/run_layer_d.py`): rebuild weights with the rule, run the same harness path.
- Layer C 24h MLP book (best v1 config): reuse the cached per-split predictions in `data/layerC/h24/` (no retraining); rebuild the book with the rule via `xsection/layer_c/book.py`, same splits, same costs, same band rule.
Report per book: median split Sharpe, splits positive /45, costs ×2 median, +1 bar median, max drawdown, worst single-day loss, worst single-coin daily contribution (the EVAA-type squeeze metric), DSR at N = trial_count after append, PBO over the 2 configs. The row counts 4 configs (2 configs × 2 books).
Output: `factors/short_filter.py` (pure function: weights, listing dates, dollar volume → filtered weights), `scripts/run_v2_h8.py`, `reports/v2_h8.md`, tests (filter never adds shorts, never touches longs, cap holds, uses only data ≤ decision time).

## Task 2 — V2-H7 Hull-style bounded-Kelly sizing for the B + D book (2 configs: `plain`, `kelly`)
Book = 50/50 risk-weighted combination of the Layer B trend book (v2 basket, `connectors/layerab.BASKET_V2`, the weekly Layer B rule from `trend/layer_b.py`) and the Layer D 5-factor book (crypto, daily). Align on business days (Layer D daily returns summed into business-day buckets). `plain` = combined book at 10% annual vol target (60-day EWMA of the combined book's returns, through t only).
`kelly`: per sleeve, μ = trailing 252-business-day mean of the sleeve's own net returns, σ² = trailing 63-day variance; sleeve multiplier m = clip(1 + k·tanh(μ/(σ²·s)), 0, 2); new multiplier = 0.75·m + 0.25·previous; then rescale the total book to the same 10% vol target. k ∈ {0.5, 1}, s ∈ {50, 100} chosen on each CPCV split's train rows only (max train Sharpe), applied to test rows.
Use v1 costs (each sleeve's own cost model, already in its runner). CPCV N=10, k=2, label horizon 8 calendar days, embargo 30 days, periods_per_year 252.
Report: median split Sharpe, splits positive /45, costs ×2, +1 day, max DD, DSR, PBO over the 2 configs, SPA p vs BTC and vs 60/40 BTC/GLD, chosen (k, s) counts. 2 configs.
Output: `stack/sizing.py`, `scripts/run_v2_h7.py`, `reports/v2_h7.md`, tests (multiplier in [0,2], smoothing, no lookahead in μ/σ², k,s fit on train only).

## Inputs
- `scripts/run_layer_b.py`, `scripts/run_layer_d.py`, `scripts/run_layer_c.py`, `scripts/run_v2_h9.py` — follow their patterns (split Sharpes, stress, report, TRIAL_LOG append).
- `validation/*` harness; `connectors/layerab.py`; `xsection/layer_c/*`; `factors/*`.

## Acceptance test
- `python3 -m pytest -q` all pass (currently 145 + new).
- Both runners complete; both reports exist with every number listed; TRIAL_LOG has one row `V2-H8` (configs 4) and one row `V2-H7` (configs 2).
- Report headers carry: "Research only. No component has passed validation (D-037)."

## Report excerpts and numbers you need
> v1 §4 pass rules: median split Sharpe > 0; ≥ 27/45 splits positive; PBO < 0.5; survives costs ×2 and +1 bar; DSR ≥ 0.95 = portfolio gate (separate). Decision at close t, fill at t+1. Costs D-012/D-014/D-022 as already implemented in each layer's runner. DSR trial count never reduced.
> Motivation for H8: EVAA short squeeze (+188% in a day) dominated recent replay losses.

## Constraints
- Do NOT touch: prereg/PREREG_*.md, DECISIONS.md, PLAN.md, STATUS.md, existing reports, paper/, bot/, regime/. Do not change existing functions' behaviour; add parameters with defaults that reproduce current results.
- Budget: ≤ 60 min wall clock per run; 2 threads. Never commit data/.
- Commit per step, prefixes `V2-H8:` / `V2-H7:`. Do not push.
- If a task cannot be done as briefed (e.g. listing dates unavailable), stop that task, report why, and continue with the other.

## First action
Re-read this brief. Restate mission, tasks and acceptance tests. Then work.

## Last action
Self-check against both acceptance tests.

## Return format
- Both result tables; one-line PASS/FAIL per config per v1 §4 + why
- Choices the brief left open; bugs fixed
- Files changed; commits
