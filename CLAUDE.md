# CLAUDE.md — rules for every session and every agent

Read this file, then PLAN.md, STATUS.md, DECISIONS.md before doing anything. Update STATUS.md last.

## Mission
1. An honestly validated cross-asset risk-on/risk-off model (crypto + the 11-asset basket), fake money only.
2. A clearly automated X account that posts model state, signals and the full track record, losses included.
3. A business plan to earn from the account without becoming a signal-seller scam or breaking finfluencer rules.
Source of truth: the research report "Model-Trading-: What Kaggle Winners, the Literature, and Honest Validation Say..." (referred to as **the report**, sections 1–5), plus DECISIONS.md.

## Phase 0 protocol (mandatory, start of every session and every subagent)
Orchestrator, before any work:
1. Restate the mission in 3 lines.
2. Read CLAUDE.md, PLAN.md, STATUS.md, DECISIONS.md. State the current task #, its acceptance test, what "done" means, what is out of scope.
3. List the report sections the task depends on and copy the exact numbers/rules it needs.
4. List failure modes (leakage, overfitting, cost underestimation, scope creep) and how each will be checked.
5. Write this session's plan as numbered steps with checkpoints. Then start.

Subagents: the orchestrator writes `briefs/<task#>-<agent>.md` from `briefs/TEMPLATE.md` before spawning. The subagent's first action is to re-read its brief and restate mission, task and acceptance test; its last action is a self-check against the acceptance test. The orchestrator reviews every return against the brief. A failed or out-of-scope return is rejected and re-briefed, never silently patched.

## Architecture (one home per concern)
| Folder | Concern |
|---|---|
| `regime/` | Layer A: risk-on probability p_t (daily, <=10 inputs) |
| `trend/` | Layer B: time-series trend, equal vol, weekly rebalance with hysteresis |
| `xsection/` | Layer C: alt-pool cross-sectional ML (G-Research pattern) |
| `factors/` | Layer D: 5-factor blend (momentum, reversal, trend, low-vol, illiquidity) |
| `stack/` | Layer E: stacking on purged OOS predictions, sizing, no-trade bands |
| `validation/` | Shared harness: CPCV, DSR, PBO, SPA, block bootstrap, stress tests. Every experiment goes through it. |
| `connectors/` | Data connectors, collectors and the local store code (D-015) |
| `data/` | Local datastore only: downloaded datasets, info.db, raw archives (gitignored, never committed) |
| `bot/` | X bot: posting, sentiment reader, templates, budget guard |
| `paper/` | Fake-money paper tracks and ledgers |
| `business/` | BUSINESS_PLAN.md and supporting analysis |
| `briefs/` | Subagent briefs |
| `prereg/` | Dated pre-registration (frozen) + append-only TRIAL_LOG.md |

Every layer emits the same schema so `stack/` can plug it in unchanged:
`timestamp` (UTC, decision time) · `asset` · `signal` (float, sign = direction, scale defined per layer) · `confidence` (0–1)

## Conventions
- Costs (D-012): Hyperliquid perps 9.5 bps per fill + realized funding + square-root slippage (Y·σ_daily·sqrt(Q/ADV), Y=1); non-Hyperliquid assets 5 bps per fill + slippage + short borrow (CRWV 3%/yr, others 0.5%/yr, D-014). Stress = costs ×2.
- The paper track detects breakage only; never claim an edge from it (D-012). No component has passed validation (D-037): every post, methodology doc and bio states that plainly; the DSR ≥ 0.95 gate stays for any "this works" claim or real capital.
- Posts mentioning an asset the owner holds carry a direction tag, "[position: long BTC]" / "[position: short BTC]" (D-013, D-014).
- DSR trial count = 1,199 + every later trial, never reduced (D-014).
- Every signal is decided at bar close t and filled at the close of t+1 (1-bar delay) at minimum.
- Bars are timestamped by open time; only fully closed bars are used.
- No result is reported without its trial being appended to `prereg/TRIAL_LOG.md`.
- Fake money only. No exchange keys, no order placement.
- Pushes gate on the task's stated check passing, no exceptions, even mid-batch (D-018). If an instruction to push conflicts with an unfinished check, confirm first.
- One commit per task step, message starts with the task number, e.g. `T1.2: move tsmom into trend/`.

## Scope discipline
- One PLAN.md task at a time. Out-of-scope ideas go to the STATUS.md parking lot.
- No refactors outside the current task. If a task grows, stop and propose a split.
- A task is done when tests pass, the acceptance test is met, STATUS.md is updated and the commit references the task #.
- PLAN.md is frozen; changes need the owner's OK, logged in DECISIONS.md.
- Drift guard: if anything contradicts PLAN.md, DECISIONS.md or the report, flag it. Don't guess.

## Model routing
- Opus: design, modeling decisions, validation review, reviewing subagent returns.
- Sonnet: implementing a briefed task (connectors, harness code, layer code).
- Haiku: mechanical work (file moves, formatting, simple tests, data plumbing).
- Tell the owner before any long or costly run.

## How to work with the owner
- Cadence (D-017): run a whole PLAN.md stage end to end; move to the next task only when the current acceptance test passes. Stop only for: irreversible/costly actions (real money, public posts, deleting data; pushing is fine), an acceptance failure that can't be fixed within the task, or a change to PLAN.md (scope, kill criteria, basket, cost model). PLAN.md gates remain stops. Fix in-task bugs inline and log them as decisions. One summary per batch, no per-task commentary.
- Before building each layer, explain in plain terms which model/method and why, then wait for OK.
- Flag the moment building starts and which model runs it.
- Results as numbers + a one-line verdict. No extra commentary.
- If something fails validation, say so. Don't tune until it passes.
