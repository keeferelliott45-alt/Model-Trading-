# STATUS.md — session handoff (update last, every session)

**Updated:** 2026-11-29 · **Current task:** T1.2 (move layer logic into layer homes). T1.1 done. Phase 0 complete.

## Done
- Phase 0 run: report (13 pages) and repo read.
- Created CLAUDE.md (rules, architecture, Phase 0 protocol, model routing), PLAN.md (draft v1), DECISIONS.md (7 accepted, 8 open), briefs/TEMPLATE.md, prereg/TRIAL_LOG.md (backfilled: 1,178 configurations), business/BUSINESS_PLAN.md outline, empty layer folders (regime, trend, xsection, factors, stack, validation, bot).
- No model code written. No files moved yet (moves are T1.1–T1.2).
- PLAN.md v1 approved (D-008); bot identity, disclaimers, post images, autonomy decided (D-009…D-011); T5.7 added.
- T0.2: trial log verified complete against git history (1,178 configurations).
- T1.1 (D-015): connector code moved to connectors/ (sources, collectors, store) in 3 commits 9da010f, 7709a1b, d001e7a by Haiku from briefs/T1.1-haiku.md; orchestrator re-ran the acceptance tests: imports OK, no old import paths, data paths unchanged, collectors write to data/, data/info.db and data/raw/ still ignored, no data files committed.
- T0.3: prereg/PREREG_2026-12.md signed by owner 2026-11-29 (rev 3 + Layer A 9-name basket), tagged `prereg-v1`. DSR trial count 1,199 + later trials.

## Next
1. T1.2 move existing logic into layer folders; each move must reproduce its committed report numbers.
2. T1.1 → T1.4 restructure (Haiku/Sonnet, no behaviour change).
3. T2 harness.

## Blockers
- Tag `prereg-v1` exists locally on commit 70301aa but GitHub refused the tag push from this session (HTTP 403, session policy). Owner to create it: GitHub → Releases → new tag `prereg-v1` on commit 70301aa, or push it from a local clone.

## Parking lot
- README.md and prereg/TRIAL_LOG.md still mention old paths (data_connectors/, collectors/); README fix belongs in T1.2's doc pass; TRIAL_LOG is append-only, so add a path note there instead of editing.
- Open-interest history source (needs key: Coinalyze/CoinGlass) — D-OPEN-5.
- Real whale-wallet data (Etherscan/Arkham key).
- Option skew/OI snapshots accumulate only while a collector runs; no scheduled job (GitHub Actions and scheduled tasks were blocked by the permission check earlier).
- Online learning / recency weighting for Layer C (report §1 principle 6) — consider in T3.4 design.

## Last commit
(see git log; this session's commit message starts with `T0.1:`)
