# PLAN.md — frozen plan (changes need owner OK, logged in DECISIONS.md)

Status: **v1 APPROVED 2026-11-29** (D-008), with T5.7 added.
Report = "Model-Trading-: What Kaggle Winners, the Literature, and Honest Validation Say..." Sections: §1 Kaggle, §2 evidence, §3 validation, §4 architecture, §5 X account.
Model column: who runs the step (O = Opus, S = Sonnet, H = Haiku).
Gate = stop and get owner OK before continuing.

## Phase 0 — Governance
| # | Task | Inputs | Outputs | Acceptance test | M |
|---|---|---|---|---|---|
| T0.1 | Control files + skeleton | report, repo | CLAUDE.md, PLAN.md, STATUS.md, DECISIONS.md, briefs/TEMPLATE.md, prereg/, layer folders, business outline | Files exist; owner approves PLAN.md and business outline | O |
| T0.2 | Backfill trial log | reports/*.csv, datastore/info.db hypotheses, git log | prereg/TRIAL_LOG.md (append-only) | Every past experiment family listed with date, config count, result, verdict; total trial count stated | O |
| T0.3 | Pre-registration | report §3–§4, DECISIONS.md | prereg/PREREG_2026-12.md (feature lists, horizons, model families, CPCV settings, kill criteria, holdout definition) | Owner signs off; committed and tagged `prereg-v1` before any new result is produced. **Gate.** | O |

## Phase 1 — Restructure (no behaviour change)
| # | Task | Inputs | Outputs | Acceptance test | M |
|---|---|---|---|---|---|
| T1.1 | Move connector code into `connectors/` (D-015): `data_connectors/` → `connectors/sources/`, `collectors/` → `connectors/collectors/`, `store/` → `connectors/store/`; `data/` stays the datastore | repo | connectors/ package | All imports updated and importable; data paths resolve to the same `data/` and `cache/` locations; one collector run writes to `data/`; `.gitignore` still excludes `data/info.db` and `data/raw/`; `git status` shows no data files staged before commit | H |
| T1.2 | Move existing logic into layer homes, one commit per move: factor blend → `factors/`, TSMOM → `trend/`, hourly pooled model → `xsection/`, paper runners → `paper/`; legacy experiments → `research/archive/` | repo | moved files | Each move reproduces its committed report numbers to 3 decimals | H |
| T1.3 | Shared signal schema + adapters | CLAUDE.md schema | `stack/schema.py`, one adapter per existing layer | Each layer emits `timestamp, asset, signal, confidence`; schema test passes | S |
| T1.4 | Test scaffold | — | `tests/` with pytest smoke tests per package | `pytest -q` green | H |

## Phase 2 — Validation harness (report §3), built once
| # | Task | Acceptance test | M |
|---|---|---|---|
| T2.1 | CPCV splitter: N=10 groups, k=2 (45 splits), purge = label horizon, embargo = max(1% of samples, 1 day) | Unit test: no training label overlaps any test window; 45 splits; embargo honoured | S |
| T2.2 | Deflated Sharpe (Bailey & López de Prado 2014) with full trial count from TRIAL_LOG.md + effective-N estimate; PBO via CSCV (Bailey, Borwein, López de Prado, Zhu 2017) | Reproduces textbook examples; known-null strategy gives DSR < 0.95, PBO ≈ 0.5 | S, review O |
| T2.3 | Hansen SPA vs buy-and-hold BTC and 60/40 BTC/GLD | Known-null gives p > 0.1; injected-alpha series gives p < 0.05 | S |
| T2.4 | Stationary block bootstrap, 10,000 paths, block ~1–3 months for daily | Outputs 5th-pct Sharpe, max-DD distribution, P(losing year); deterministic with seed | S |
| T2.5 | Stress suite: costs ×2, +1-bar delay, carve-outs (2018 bear, Mar 2020, 2022 LUNA/FTT, 2024 carry compression), spreads ×3 when DVOL high | One call returns a table for any strategy | S |
| T2.6 | Harness acceptance: run Layer D (existing) and the 20-ETF TSMOM through it | Full report card produced for both; numbers logged in TRIAL_LOG.md. **Gate:** owner reviews before any layer is rebuilt | O |

## Phase 3 — Layers (report §4). Each starts with a plain-language method note and waits for OK. **Gate per layer.**
| # | Task | Spec from report | Acceptance test | M |
|---|---|---|---|---|
| T3.1 | Layer D factor blend through harness | 5 factors, rank-based equal weights, hysteresis, vol targeting | Harness report card; kill criteria evaluated | S, review O |
| T3.2 | Layer B trend | TS momentum on 1/3/6/12-month lookbacks, equal ex-ante vol per asset (MOP), weekly rebalance with hysteresis; universe per D-OPEN-6 | Harness report card | S, review O |
| T3.3 | Layer A regime | <=10 inputs: VIX, DVOL, DXY trend, credit/financial conditions (FRED), funding z, stablecoin supply growth, gold/BTC trend (+ OI growth if data exists); 2–3 state Gaussian HMM or logistic, re-estimated walk-forward → p_t in [0,1] | p_t series; harness shows p_t-scaled exposure vs unscaled | O design, S build |
| T3.4 | Layer C alt-pool cross-section | Target: forward 6–24h return residualized vs pool, cross-sectionally ranked. Features: multi-horizon returns, reversal, realized vol, volume/illiquidity, funding level/change, OI change (if available), cross-sectional mean/deviation per timestamp. Models: LightGBM + CatBoost + 3-layer MLP (Gaussian noise, dropout, loss 0.6·MSE + 0.4·Pearson), 5 seeds each. Keep features stable in >=4/6 folds. Must survive 1-bar delay. | Harness report card incl. +1-bar delay; fold-stability table | O design, S build |
| T3.5 | Layer E stack and sizing | Constrained ridge or equal-risk on purged OOS predictions only; sleeve cap 40% risk; vol target 10–15% × p_t; <=0.25 Kelly; 2× leverage cap; per-asset cap; no-trade band: expected alpha > 2× round-trip cost (~19 bps) | Harness report card for the full book | O |
| T3.6 | Kill-criteria verdict | DSR < 0.95 or PBO > 0.4 → do not deploy | Written verdict in STATUS.md + DECISIONS.md. **Gate.** | O |

## Phase 4 — Paper track (only if T3.6 passes)
| # | Task | Acceptance test | M |
|---|---|---|---|
| T4.1 | Hyperliquid price + funding connector; fills at real HL prices + 9.5 bps/fill | Reconciles with HL candles for a sample day | S |
| T4.2 | Signal commit: every signal written + SHA-256 hashed + git-committed before its fill time | Hash in ledger matches committed file | S |
| T4.3 | 90-day paper run with live kill monitors (paper Sharpe < bootstrap 5th pct at day 90 → stop; DD > 1.5× bootstrap median max DD → zero; Layer C 60d IC < 0 two months running → disable C; data leak → public reset). **Not stopped early for losses.** | Daily ledger complete; monitors logged | H runs, O reviews weekly |

## Phase 5 — X bot (report §5). Starts after T2.6; build in parallel with Phase 3
| # | Task | Acceptance test | M |
|---|---|---|---|
| T5.1 | Account checklist (owner executes): bot account, "Automated" label linked to owner's account, bio says who runs it, pinned methodology/track-record post, link in bio only | Checklist signed off by owner | O |
| T5.2 | Posting client on X API pay-per-use ($0.015/post, $0.20 with URL), link-free posts, budget guard alerts at $25/month and hard-stops | Dry-run mode logs cost; guard trips in test | S |
| T5.3 | Templates + rule linter: model state/research only; no imperatives (buy/sell/get in), no price targets, no 🚀/"don't miss", no personalized replies; every signal post includes confidence and running P&L; position disclosure flag | Linter rejects a test set of bad posts, passes good ones | S |
| T5.4 | Publish pipeline: signal committed + hashed → post; daily ledger post; weekly scorecard (hit rate, Sharpe-to-date, max DD vs bootstrap band); monthly "what didn't work" thread | End-to-end dry run produces the four post types | S |
| T5.5 | Sentiment reader: curated X List (50–100 accounts), capped reads per run (e.g. 300), cached; LLM classification (bullish/bearish/neutral, asset, confidence, sarcasm) → daily crowd index per asset; run as a feature through the harness | Cost per day logged; index stored; harness verdict logged (expect contrarian/crowding use only) | S, review O |
| T5.7 | Post images: render a clear picture of the model's current state for each post type (regime probability gauge, layer signals, positions, running P&L with bootstrap band, factor-space view) from the committed signal file; plain-language captions | Images render headless from a committed signal file; owner approves the visual style | S |
| T5.6 | 30 days silent operation (posting to a private log, not X) | 30 consecutive days, no linter or budget failures. **Gate:** owner decides go-public | H |

## Phase 6 — Business plan (business/BUSINESS_PLAN.md)
| # | Task | Acceptance test | M |
|---|---|---|---|
| T6.1 | Outline | Owner approves outline | O |
| T6.2 | Draft (alongside Phase 3): positioning, audience plan, revenue paths, cost model, kill/pivot criteria, milestones | Every claim cited to the report or a source, assumptions marked | O |
| T6.3 | Verify X monetization terms on X's own help pages (report says Creator Revenue Sharing may have been replaced on 2026-09-07; secondary sources only) | Quotes + URLs + date checked | S |
| T6.4 | Compliance section: ESMA/MAR, BaFin (owner resides in Germany), Canada CSA/CIRO (owner is Canadian); "disclaimers don't protect you" | Each rule quoted with source; marked "not legal advice" | O |
| T6.5 | Finalize after 30 days of bot data | Low/base/high revenue cases filled with real follower/impression data | O |

## Out of scope (until a task says otherwise)
Real money or exchange keys · paid signals (needs a securities lawyer first) · new data vendors that cost money · sub-hour horizons (report §4) · more than 10 regime inputs.
