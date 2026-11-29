# STATUS.md — session handoff (update last, every session)

**Updated:** 2026-11-29 · **Current task:** T0.1 (control files + skeleton) — waiting for owner approval of PLAN.md and the business plan outline.

## Done
- Phase 0 run: report (13 pages) and repo read.
- Created CLAUDE.md (rules, architecture, Phase 0 protocol, model routing), PLAN.md (draft v1), DECISIONS.md (7 accepted, 8 open), briefs/TEMPLATE.md, prereg/TRIAL_LOG.md (backfilled: 1,178 configurations), business/BUSINESS_PLAN.md outline, empty layer folders (regime, trend, xsection, factors, stack, validation, bot).
- No model code written. No files moved yet (moves are T1.1–T1.2).

## Next
1. Owner approves PLAN.md and business outline; decides D-OPEN-1 … D-OPEN-8.
2. T0.2: confirm trial log completeness. T0.3: write and freeze prereg (gate).
3. T1.1 → T1.4 restructure.

## Blockers
- Owner decisions D-OPEN-1 (holdout), D-OPEN-2 (costs/venue), D-OPEN-6 (Layer B universe), D-OPEN-8 (human X handle).

## Parking lot
- Open-interest history source (needs key: Coinalyze/CoinGlass) — D-OPEN-5.
- Real whale-wallet data (Etherscan/Arkham key).
- Option skew/OI snapshots accumulate only while a collector runs; no scheduled job (GitHub Actions and scheduled tasks were blocked by the permission check earlier).
- Online learning / recency weighting for Layer C (report §1 principle 6) — consider in T3.4 design.

## Last commit
(see git log; this session's commit message starts with `T0.1:`)
