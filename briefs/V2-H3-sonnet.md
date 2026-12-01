# Brief: V2-H3 — sonnet

**Mission (1 line):** Honestly validated risk-on/risk-off model + credible automated X account + clean business plan.
**How this subtask serves it:** This tests the approved on-chain block for Layer A (prereg/PREREG_v2.md row V2-H3; DECISIONS D-043).

Read DECISIONS.md D-034, D-035, D-038, D-043 first.

## Task
Run Layer A with 10 inputs: the 8 frozen inputs (`regime/inputs.py`) plus 2 on-chain inputs.
- `btc_netflow_z7`: BTC exchange net flow (inflow − outflow, native units) over the trailing 7 days, as a 252-day z-score (expanding until 252, min 30), like the existing `zscore`.
- `btc_mvrv_z`: BTC MVRV (CoinMetrics `CapMVRVCur`), as a 252-day z-score.
- Both series come from the CoinMetrics community API (`https://community-api.coinmetrics.io/v4/timeseries/asset-metrics`, asset `btc`, frequency 1d, no key). Use default headers and cache under `data/layerAB/`.
- Each is lagged 1 business day, the same way `build_inputs` lags its inputs.
- First step: confirm both metrics are returned on the community tier. If exchange flow metrics such as `FlowInExNtv`/`FlowOutExNtv` are not available, STOP: do not substitute a different series, append no trial, and return what the API offered.

Configs (3): `hmm2`, `hmm3`, `logit`.
- The logistic label is the prereg label (D-035 form) on the 9-asset v2 basket `connectors/layerab.BASKET_V2`: the equal-weight basket's forward 20-day return > 0.
- The risk-on basket to scale = BASKET_V2 minus GLD and SLV (7 names). Same inverse-vol basket and the same scaled-vs-unscaled evaluation as v1 (`regime/evaluate.py`, `scripts/run_layer_a.py`).
- Add parameters with defaults so the v1 behaviour is unchanged (a test must show that). Do not edit v1 behaviour.
- Everything else as v1 Layer A: filtered (forward-only) HMM probabilities, per-split standardisation on train rows, CPCV N=10 k=2, the v1 label horizon and embargo, v1 costs, stress (costs ×2, +1 day).

Write:
- `scripts/run_v2_h3.py`.
- `reports/v2_h3.md`, with this header: "Research only. No component has passed validation (D-037)."
- Tests: no lookahead in the new inputs, the 1-business-day lag holds, and the v1 path is unchanged.

TRIAL_LOG: append one row `V2-H3` (configs 3) BEFORE the report is written. Make the append idempotent.

## Acceptance test
- `python3 -m pytest -q` all pass.
- The report shows, per config: median split Sharpe of scaled-minus-unscaled, positive /45, costs ×2, +1 day, DSR at the new N, and PBO over the 3. Also list each new input's start date and the sample start.
- TRIAL_LOG has exactly one new row.

## Pass rules (v1 §4)
- Median split Sharpe > 0.
- ≥ 27/45 positive.
- PBO < 0.5.
- Survives costs ×2 and +1 day.
- DSR ≥ 0.95 is the separate gate.
- Nothing may be called validated (D-037).

## Constraints
- Do NOT touch: prereg/PREREG_*.md, DECISIONS.md, PLAN.md, STATUS.md, existing reports, xsection/ (another agent is working there right now), paper/, bot/.
- Another agent commits in this repo at the same time. Stage only your own files by explicit path, never `git add -A`. If `.git/index.lock` exists, wait and retry.
- One run, no tuning. Budget ≤ 30 min. Never commit data/.
- Commit per step with prefix `V2-H3:`. Do not push.

## First action
Re-read this brief. Restate the task and the acceptance test, then work.

## Last action
Self-check against the acceptance test.

## Return format
- Results table, plus PASS/FAIL per config and why.
- The data availability check result.
- Choices the brief left open.
- Files changed and commits.
