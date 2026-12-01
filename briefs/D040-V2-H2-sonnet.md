# Brief: D-040 book fix, then V2-H2 — sonnet

**Mission (1 line):** Honestly validated risk-on/risk-off model + credible automated X account + clean business plan.
**How this subtask serves it:** Makes the Layer C book match its registered design (D-025), then tests the registered weekly horizon (V2-H2).

Read DECISIONS.md D-025, D-031, D-040 and prereg/PREREG_v2.md row V2-H2 first.

## Task 1: D-040 bug fix (no new trials)
- In `xsection/layer_c/book.py` `band_weights`: after the band step, scale each side down proportionally so long gross ≤ 0.5 and short gross ≤ 0.5. Never scale up; the band logic is otherwise unchanged.
- Expose this as `cap_sides=True`, the new default. `cap_sides=False` must reproduce the old cached results exactly, and a test must check that.
- Rerun the books for h24, h12 and h6 from the cached per-split predictions in `data/layerC/h{24,12,6}/`, with no retraining. Use the same pass-rule metrics as the original reports.
- Also rerun V2-H8 on the Layer C book with the corrected book (`scripts/run_v2_h8.py`, C part only).
- Write `reports/layerC_D040_corrected.md`. Header: "Research only. No component has passed validation (D-037)."
- Report, per config, old vs corrected: median split Sharpe, positive /45, costs ×2, +1 bar, mean long gross, mean short gross, PBO over the 12 configs, and the V2-H8 C with/without numbers.
- Do NOT append TRIAL_LOG rows; this is a bug-fix rerun of existing configs (as with D-031). Instead, append one italic note line under the table in TRIAL_LOG, like the existing D-031 note.
- Tests:
  - gross caps hold;
  - `cap_sides=False` gives identical output to the old version;
  - longs and shorts are only ever scaled down, never flipped.

## Task 2: V2-H2 weekly horizon for Layer C (4 configs: lgbm, catboost, mlp, blend)
- Target = forward 168h residual rank. Rebalance every 168h.
- Use the same features, nested selection, models, 5 seeds and band rule (38 bps over h=168) as v1 Layer C, via `scripts/run_layer_c.py` / `xsection/layer_c/run.py`. Add an `h=168` option only. Use the corrected book (cap_sides=True).
- CPCV N=10, k=2; purge = the 168h label span; embargo per prereg (max(1% of samples, 1 day)).
- Checkpoint per split/model/seed under `data/layerC/h168/` so a restart resumes.
- Append the TRIAL_LOG row `C-h168` (configs 4) BEFORE writing `reports/layerC_h168.md` and `_splits.csv`.
- Report the same metrics as `reports/layerC_h24.md`, plus DSR at the new N and PBO over the 4 configs.

## Acceptance test
- `python3 -m pytest -q` all pass (currently 157 + new).
- Both reports exist with every number listed.
- TRIAL_LOG has exactly one new row (`C-h168`) and one D-040 note.

## Pass rules (v1 §4)
Median split Sharpe > 0; ≥ 27/45 splits positive; PBO < 0.5; survives costs ×2 and +1 bar; DSR ≥ 0.95 is the separate portfolio gate. D-037: nothing can be called validated.

## Constraints
- Do NOT touch: prereg/PREREG_*.md, DECISIONS.md, PLAN.md, STATUS.md, existing reports (write new files only), paper/, bot/.
- One run per task, no tuning after results. A crash means fix the bug, rerun, and log it in your return.
- Budget: the h168 run is ≤ 120 min wall clock with 2 threads. Run it in the background with checkpoints and poll. Kill by PID, never `pkill -f`. Never commit data/.
- Commit per step, prefixes `D-040:` / `V2-H2:`. Do not push.

## First action
Re-read this brief. Restate the tasks and acceptance test. Then work.

## Last action
Self-check against the acceptance test.

## Return format
- The old vs corrected table, and the h168 table; PASS/FAIL per config + why
- Choices the brief left open; bugs fixed
- Files changed; commits
