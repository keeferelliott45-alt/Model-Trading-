# STATUS.md — session handoff (update last, every session)

**Updated:** 2026-11-29 · **Current task:** Plan v2 (D-020) then T2 harness batch. Phase 0 and Phase 1 (T1.1–T1.4) complete.

## Done
- Phase 0 run: report (13 pages) and repo read.
- Created CLAUDE.md (rules, architecture, Phase 0 protocol, model routing), PLAN.md (draft v1), DECISIONS.md (7 accepted, 8 open), briefs/TEMPLATE.md, prereg/TRIAL_LOG.md (backfilled: 1,178 configurations), business/BUSINESS_PLAN.md outline, empty layer folders (regime, trend, xsection, factors, stack, validation, bot).
- No model code written. No files moved yet (moves are T1.1–T1.2).
- PLAN.md v1 approved (D-008); bot identity, disclaimers, post images, autonomy decided (D-009…D-011); T5.7 added.
- T0.2: trial log verified complete against git history (1,178 configurations).
- T1.1 (D-015): connector code moved to connectors/ (sources, collectors, store) in 3 commits 9da010f, 7709a1b, d001e7a by Haiku from briefs/T1.1-haiku.md; orchestrator re-ran the acceptance tests: imports OK, no old import paths, data paths unchanged, collectors write to data/, data/info.db and data/raw/ still ignored, no data files committed.
- T1.2: 7 move commits eb8387c..700b6e3 (Haiku, briefs/T1.2-haiku.md). Verification per D-016 in reports/T1.2_verification.md: (a) 27/27 PASS (hourly grid via D-019 noise rule); (b) 22/27 match committed reports, 5 hourly-pool files differ by data drift; paper ledgers unchanged. README paths fixed; TRIAL_LOG path note appended.
- Process: D-017 batch cadence, D-018 push gating.
- T1.3: stack/schema.py + adapters for factors/trend/xsection, 19 tests (Sonnet, b97a727). T1.4: smoke tests, full suite 57 passed in ~2 s (Haiku, aac67ed). Both re-verified by orchestrator.
- T0.3: prereg/PREREG_2026-12.md signed by owner 2026-11-29 (rev 3 + Layer A 9-name basket), tagged `prereg-v1`. DSR trial count 1,199 + later trials.

## Next
1. Plan v2 roadmap (D-020) committed.
2. T2 harness batch (T2.1–T2.8), gate at T2.8.

## Blockers
- Tag `prereg-v1` exists locally on commit 70301aa but GitHub refused the tag push from this session (HTTP 403, session policy). Owner to create it: GitHub → Releases → new tag `prereg-v1` on commit 70301aa, or push it from a local clone.

## Parking lot
- paper/SPEC.md (retired tracks) and prereg/PREREG_2026-12.md line 28 still cite pre-move paths; both are frozen documents, left as historical record.
- Open-interest history source (needs key: Coinalyze/CoinGlass) — D-OPEN-5.
- Real whale-wallet data (Etherscan/Arkham key).
- Option skew/OI snapshots accumulate only while a collector runs; no scheduled job (GitHub Actions and scheduled tasks were blocked by the permission check earlier).
- Online learning / recency weighting for Layer C (report §1 principle 6) — consider in T3.4 design.

## Last commit
(see git log; this session's commit message starts with `T0.1:`)
