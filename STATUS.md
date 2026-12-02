# STATUS.md — session handoff (update last, every session)

**Updated:** 2026-12-02 · **Current task:** none. D-048 done: paper/v3_soft forward track started (run `python3 paper/v3_soft/run.py` daily, on demand), Model Explorer https://claude.ai/artifact/LSafSsWPgumG57GuXLQhR2 (rebuild: `python3 paper/explorer/build.py --out <path>`), options snapshot collector (`python3 connectors/collectors/options_snap.py`, daily; AMD missing 2026-12-02, Yahoo 429). Nothing has passed validation (D-037).

## Done
- D-040 corrected Layer C book: all 12 v1 configs worse (h24 MLP 0.16 → -0.13); PBO 0.65. V2-H2 weekly Layer C: best MLP 0.29, 25/45, FAIL. D-041 short rule lifts the corrected h24 MLP book to 0.73 (risk rule, no edge claim).
- V2-H3 on-chain Layer A (b5b9f3c): hmm2 -0.50 (8/45), hmm3 -0.84 (7/45), logit -0.63 (12/45), PBO 0.76: all FAIL. CoinMetrics flow data is 'flash' (revisable, not point-in-time). N=1,234.
- Phase 0 run: report (13 pages) and repo read.
- Created CLAUDE.md (rules, architecture, Phase 0 protocol, model routing), PLAN.md (draft v1), DECISIONS.md (7 accepted, 8 open), briefs/TEMPLATE.md, prereg/TRIAL_LOG.md (backfilled: 1,178 configurations), business/BUSINESS_PLAN.md outline, empty layer folders (regime, trend, xsection, factors, stack, validation, bot).
- No model code written. No files moved yet (moves are T1.1–T1.2).
- PLAN.md v1 approved (D-008); bot identity, disclaimers, post images, autonomy decided (D-009…D-011); T5.7 added.
- T0.2: trial log verified complete against git history (1,178 configurations).
- T1.1 (D-015): connector code moved to connectors/ (sources, collectors, store) in 3 commits 9da010f, 7709a1b, d001e7a by Haiku from briefs/T1.1-haiku.md; orchestrator re-ran the acceptance tests: imports OK, no old import paths, data paths unchanged, collectors write to data/, data/info.db and data/raw/ still ignored, no data files committed.
- T1.2: 7 move commits eb8387c..700b6e3 (Haiku, briefs/T1.2-haiku.md). Verification per D-016 in reports/T1.2_verification.md: (a) 27/27 PASS (hourly grid via D-019 noise rule); (b) 22/27 match committed reports, 5 hourly-pool files differ by data drift; paper ledgers unchanged. README paths fixed; TRIAL_LOG path note appended.
- Process: D-017 batch cadence, D-018 push gating.
- T4.1 Layer A (HMM-2, HMM-3, logistic, logistic-prereg; 88163a7, 4f0acba): all FAIL every rule (scaling by p_t cuts exposure and hurts; median split Sharpe of the difference -0.80..-0.88), PBO 0.42. T4.2 Layer B (400f5c6): basket11 median split Sharpe 0.71, 38/45 positive, costs x2 0.58, +1 day 0.81 (rules 1,2,4,5 PASS) but PBO 0.50 over 2 configs fails rule 3; etf20 0.33, 42/45, same rule-3 fail. DSR basket11 0.14 at N=1,218. D-035 drift fix. Trials 1,219. PREREG v2 drafted (unsigned).
- Layer C 12h and 6h full runs: FAIL (D-032); Layer C PBO over 12 configs 0.52. Plan: T7 content pipeline added (D-033).
- T4.3 Layer D via harness with prereg costs (Sonnet, 33537a8), reported only: 5-factor median split Sharpe 0.32 (30/45 positive), negative at costs x2 (-0.37); low-vol 0.07; DSR ~0.001 at N=1,205. Excluded from pass/fail (prereg §2).
- T2.8 approved by owner. D-024 auto-rendered post images (T5.7a). Layer C method approved; D-025..D-030 logged.
- T3 build (Sonnet, d63ea0f..20fffdd): xsection/layer_c/, 118 tests. Full 24h run (45 splits x 5 seeds x 3 models, 51 min): 0/4 configs pass prereg §4. Best: MLP median split Sharpe 0.158, 25/45 splits positive (needs 27), DSR 0.012 at N=1,203. D-031 flat-split fix.
- Plan v2 roadmap T2–T6 (D-020, 15057b5). D-021 DSR variance term, D-022 $100k slippage book.
- T2 harness (Sonnet, briefs/T2-sonnet.md): validation/{cpcv,dsr,pbo,bootstrap,spa,costs,stress,report_card}.py, 8 task commits 587c518..ddda3cc + fixes e4e0a2d (CPCV purge over the full label span) and ed55429 (20-seed PBO acceptance), both per D-023. Suite 95 passed. Acceptance: planted edge PASS (median split Sharpe 8.66, 100% splits > 0, PBO 0.000, DSR 1.00, SPA p 0.000), pure noise REJECT (DSR 0.000 at N=1,199, 20-seed mean PBO 0.502, SPA p 1.0).
- T1.3: stack/schema.py + adapters for factors/trend/xsection, 19 tests (Sonnet, b97a727). T1.4: smoke tests, full suite 57 passed in ~2 s (Haiku, aac67ed). Both re-verified by orchestrator.
- T0.3: prereg/PREREG_2026-12.md signed by owner 2026-11-29 (rev 3 + Layer A 9-name basket), tagged `prereg-v1`. DSR trial count 1,199 + later trials.

## Next
1. Layer C 12h run, then 6h (D-027); final Layer C PBO over all 12 configs.
2. Then T4 (Layers A, B, D): method note + owner OK per layer.

## Blockers
- Tag `prereg-v2` exists locally on 60a3276; owner pushes it (same 403 policy as prereg-v1).
- Tag `prereg-v1` exists locally on commit 70301aa but GitHub refused the tag push from this session (HTTP 403, session policy). Owner to create it: GitHub → Releases → new tag `prereg-v1` on commit 70301aa, or push it from a local clone.

## Parking lot
- Layer D book: the EVAA squeeze on 2026-11-29 cost -96% in one day (V2-H8). Layer D sizing has no per-coin cap; the H8 filter cuts this to -12%. Revisit only under a new registered hypothesis.
- paper/SPEC.md (retired tracks) and prereg/PREREG_2026-12.md line 28 still cite pre-move paths; both are frozen documents, left as historical record.
- Open-interest history source (needs key: Coinalyze/CoinGlass) — D-OPEN-5.
- Real whale-wallet data (Etherscan/Arkham key).
- Option skew/OI snapshots accumulate only while a collector runs; no scheduled job (GitHub Actions and scheduled tasks were blocked by the permission check earlier).
- Online learning / recency weighting for Layer C (report §1 principle 6) — consider in T3.4 design.

## Last commit
(see git log; this session's commit message starts with `T0.1:`)
