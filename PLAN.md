# PLAN.md — frozen plan (changes need owner OK, logged in DECISIONS.md)

Status: **v1 APPROVED 2026-11-29** (D-008), with T5.7 added. **v2 roadmap (T2–T6) added 2026-11-29 per owner instruction (D-020).** Phases 0–1 unchanged.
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

## Plan v2 (2026-11-29, D-020) — remaining roadmap
Model column: O = Opus, S = Sonnet, H = Haiku. "Dep" = tasks that must be done first. Gate = stop for owner OK.
Every T3–T5 result appends its configurations to `prereg/TRIAL_LOG.md` before it is reported (CLAUDE.md).

## T2 — Validation harness (`validation/`, built once, every layer uses it). Report §3, prereg §1.
| # | Task | Inputs | Outputs | Acceptance test | Dep | M |
|---|---|---|---|---|---|---|
| T2.1 | CPCV splitter | timestamp index, label horizon, N=10, k=2 | `validation/cpcv.py`: 45 (train, test) splits + the 9 reassembled backtest paths | Unit tests: 45 splits; no train sample whose label window [t, t+h] overlaps any test group (purge = label horizon); embargo after each test group = max(1% of samples, 1 day), or 1 month when the label uses monthly lookbacks (prereg §1, overrides "≥1 day"); every sample tested exactly k times | T1.4 | S |
| T2.2 | Deflated Sharpe | return series, trial count from TRIAL_LOG | `validation/dsr.py`: DSR (Bailey & López de Prado 2014), `trial_count()` = 1,199 + rows appended after registration | Unit tests: N read from TRIAL_LOG and never < 1,199; matches a hand-computed reference case to 1e-6; skew/kurtosis terms included | T1.4 | S |
| T2.3 | PBO via CSCV | T × configs return matrix | `validation/pbo.py`: PBO (Bailey, Borwein, López de Prado, Zhu 2017), S = 16 blocks, all 12,870 combinations | Unit tests: identical-noise configs → PBO ≈ 0.5 (0.35–0.65); one planted-edge config among noise → PBO < 0.1 | T1.4 | S |
| T2.4 | Hansen SPA | strategy returns, benchmark returns | `validation/spa.py`: SPA p-value vs buy-and-hold BTC and vs 60/40 BTC/GLD (daily rebalanced), stationary-bootstrap based | Unit tests: noise vs benchmark → p > 0.1; planted alpha → p < 0.05 | T2.5 | S |
| T2.5 | Stationary block bootstrap | daily return series | `validation/bootstrap.py`: 10,000 paths, mean block 21 days; 5th-pct Sharpe, max-DD median and 95th pct, P(losing year) | Deterministic with seed; mean block length within ±10% of 21; reproduces analytic Sharpe of an i.i.d. series within sampling error | T1.4 | S |
| T2.6 | Stress harness | strategy weights + asset returns + cost model | `validation/stress.py`: costs ×2, +1-bar delay, carve-outs 2018-01-01..12-31, 2020-02-15..04-30, 2022-05-01..12-31, 2024-01-01..12-31, spreads ×3 when BTC DVOL > its 90th pct (prereg §1) | Unit tests: delay shifts weights by exactly one bar; cost ×2 doubles cost drag exactly; carve-out dates exact | T2.7 | S |
| T2.7 | Cost model | weights, prices, dollar volume, funding | `validation/costs.py`: Hyperliquid perps 9.5 bps/fill + realized funding + slippage Y·σ_daily·sqrt(Q/ADV), Y=1; non-Hyperliquid 5 bps/fill + slippage + short borrow (CRWV 3%/yr, others 0.5%/yr) (D-012, D-014) | Unit tests: each component computed by hand on a 3-asset toy matches to 1e-9 | T1.4 | S |
| T2.8 | Harness acceptance on synthetic data | synthetic panel with a planted edge; pure-noise panel | `validation/report_card.py` (one call → full card) + `reports/harness_acceptance.md` | Planted edge: median CPCV Sharpe > 0, ≥ 60% splits positive, PBO ≤ 0.4, SPA p < 0.05, DSR ≥ 0.95 at N = 1. Pure noise: DSR < 0.95 at N = 1,199, PBO ≈ 0.5, SPA p > 0.1. Both cards logged; synthetic trials are NOT added to the DSR count (they are tests, not strategy trials). **Gate:** owner reviews before T3 | T2.1–T2.7 | O review, S build |

## T3 — Layer C rebuild (`xsection/`, alt-pool cross-section). Prereg §2 Layer C, report §4. Method note + owner OK before T3.1 (CLAUDE.md).
| # | Task | Inputs | Outputs | Acceptance test | Dep | M |
|---|---|---|---|---|---|---|
| T3.1 | Target | hourly bars, PIT top-30 universe (isRwa excluded) | forward 6/12/24 h return residualized vs equal-weight pool, cross-sectionally ranked | Unit tests: target at t uses only bars after t+1-bar delay; ranks in [0,1]; pool mean of residuals = 0 | T2.8 | S |
| T3.2 | Features | hourly bars, Bitget/HL funding | frozen prereg feature list incl. cross-sectional mean and deviation per timestamp | Feature list equals prereg §2 exactly; no feature uses data after t | T3.1 | S |
| T3.3 | Nested feature-stability selection | features, CPCV splits | selection inside each CPCV training set only (6 inner rolling folds, keep top-half gain rank in ≥ 4/6) (D-012) | Test: selection never sees test-group rows; per-split feature lists saved | T3.2, T2.1 | S |
| T3.4 | Models | selected features | LightGBM + CatBoost + 3-layer MLP (noise, dropout, BatchNorm, loss 0.6·MSE + 0.4·(1−Pearson)), 5 seeds each, equal blend. LightGBM `deterministic=True, force_row_wise=True`, fixed threads (D-019) | Two identical runs give bit-identical LightGBM predictions | T3.3 | O design, S build |
| T3.5 | Harness run | OOS predictions → signals (schema) → long/short book with costs | report card; 12 configs appended to TRIAL_LOG | Prereg §4 per-layer rules evaluated and reported PASS/FAIL per config | T3.4 | S, O review |
| T3.6 | 1-bar delay check | T3.5 books | +1 extra bar of delay stress | Rule 5 of prereg §4 reported; layer excluded if it fails | T3.5 | S |

## T4 — Layers A, B, D. Prereg §2. Method note + owner OK before each layer.
| # | Task | Inputs | Outputs | Acceptance test | Dep | M |
|---|---|---|---|---|---|---|
| T4.1 | Layer A regime (`regime/`) | 8 prereg inputs (FRED, Deribit, DXY, DefiLlama, gold/BTC) | p_t from 2-state HMM, 3-state HMM, logistic; walk-forward monthly refit | 3 configs logged; scaled-vs-unscaled test on the 9-name risk-on basket (BTC, ETH, CRWV, MU, AMD, AVGO, CEG, DLR, FCX, equal risk; D-014), prereg §4 rules on the difference | T2.8 | O design, S build |
| T4.2 | Layer B trend (`trend/`) | 11-asset basket daily; 20 ETFs | 1/3/6/12-month sign blend, equal vol, weekly rebalance with 25% hysteresis; 20-ETF benchmark | 2 configs logged; prereg §4 rules; non-Hyperliquid costs per D-014 | T2.8 | S, O review |
| T4.3 | Layer D factors (`factors/`) | existing rules | report card, flagged "reported only" | Wired into the schema and the harness; excluded from all pass/fail evidence (prereg §2) | T2.8 | S |

## T5 — Stack, bot, paper track. Prereg §2 Layer E, §3–§5; report §5.
| # | Task | Inputs | Outputs | Acceptance test | Dep | M |
|---|---|---|---|---|---|---|
| T5.1 | Layer E stack (`stack/`) | purged OOS signals of passing layers (+ D reported separately) | equal-risk and constrained-ridge books; sleeve ≤ 40% risk; vol target 12% × p_t; Kelly ≤ 0.25; gross ≤ 2×; per-asset ≤ 20%; no-trade band 2 × 19 bps | 2 configs logged; constraints asserted in tests | T3.6, T4.1–T4.3 | O |
| T5.2 | Portfolio gate | stacked book | DSR (N = 1,199 + running total) and book PBO | DSR ≥ 0.95 and PBO ≤ 0.4 → may proceed to T5.8; otherwise stop and report. **Gate** | T5.1 | O |
| T5.3 | Wording/compliance checker (`bot/`) | draft posts | linter: no imperatives (buy/sell/get in), no price targets, no 🚀/"don't miss", no personalized replies; requires confidence + running P&L on signal posts; direction tag "[position: long|short X]" when the owner holds X (D-013, D-014) | Rejects a fixed bad-post test set, passes a good-post set | T1.4 | S |
| T5.4 | Posting pipeline | signal files | X API pay-per-use client (dry-run default), budget alert at $25/month with hard stop, link-free posts, signal committed + SHA-256 hashed before posting; account checklist for the owner (Automated label, plain bio naming the owner, D-009) | Dry run logs cost per post; budget guard trips in test; hash in ledger matches committed file | T5.3 | S |
| T5.5 | Sentiment reader | curated X List (50–100 accounts) | capped reads per run (e.g. 300), cached; LLM classification (bullish/bearish/neutral, asset, confidence, sarcasm) → daily crowd index; tested as a feature through the harness | Cost per day logged; harness verdict logged; never used as a direct signal unless it passes | T5.4, T2.8 | S, O review |
| T5.6 | Ledger + scorecards | paper fills | daily ledger, weekly scorecard (hit rate, Sharpe-to-date, max DD vs bootstrap band), monthly "what didn't work" thread generator | Generated from a fixture ledger; numbers recomputed independently | T5.4 | S |
| T5.7a | Post-image page template (D-024) | committed signal/ledger files | `bot/render/`: an HTML page template (HTML + a pinned chart library) with sections for risk-on gauge, positions, P&L with bootstrap band, factor-space view; a headless-browser step (Playwright/Chromium screenshot) that renders a fresh PNG from data for every post, automatically, no manual images | Same input → same PNG (pixel hash stable across two runs); renders all sections from a fixture in < 30 s; works offline (no external fetch at render time) | T5.6 | S |
| T5.7 | Post images | committed signal file + T5.7a page | one render call per post type built on the T5.7a page (daily state post, weekly scorecard, monthly failure thread); plain captions (D-011) | All three post types render headless from fixtures through the same page; owner approves style | T5.7a | S |
| T5.8b | Breakage-only paper track (D-037) | Layers B + D stacked book (equal risk), Hyperliquid prices for crypto legs, 9.5 bps/fill placeholder + funding + slippage; non-HL legs per D-014 | fake-money ledger; every post/doc/bio carries the D-037 "no component has passed validation; unvalidated research, not a signal" statement | Runs daily; no edge claims anywhere; linter (T5.3) enforces the D-037 statement on every post | T5.3, T5.6 | S |
| T5.8 | 90-day paper track | real Hyperliquid prices + funding, full cost model | live fake-money book; kill monitors from prereg §3 | Runs 90 days, not stopped early for ordinary losses; detects breakage only, never used to claim an edge (D-012). Starts only if T5.2 passed. **Gate** to start | T5.2, T5.6 | H runs, O weekly review |
| T5.9 | 30-day silent run | bot pipeline | posts written to a private log, not X | 30 consecutive days with no linter or budget failure. **Gate:** owner decides go-public (public posting is irreversible) | T5.4–T5.7 | H |

## T6 — Business plan
| # | Task | Inputs | Outputs | Acceptance test | Dep | M |
|---|---|---|---|---|---|---|
| T6.1 | Draft | outline, report | full `business/BUSINESS_PLAN.md` with assumptions marked | Every claim cited; low/base/high cases present | — | O |
| T6.2 | Verify X monetization terms | X help pages | quotes + URLs + check date | Current terms confirmed from X's own pages | — | S |
| T6.3 | Compliance re-check | current ESMA, BaFin, CSA/CIRO guidance (re-checked, not assumed from the Nov 2026 report) | compliance section with sources and access dates, marked "not legal advice" | Each rule quoted with source and date | — | O |
| T6.4 | Finalize | 30 days of bot data from T5.9 | final plan, revenue cases filled with real data | Owner sign-off | T5.9 | O |

## T7 — Content pipeline (D-033; starts after T5.9)
| # | Task | Inputs | Outputs | Acceptance test | Dep | M |
|---|---|---|---|---|---|---|
| T7.1 | n8n workflows | committed signals, images, ledgers | scheduled X posts (bot account) and TikTok uploads from repo artifacts; budget guard reused | Dry-run workflow posts to a private target; schedule and budget guard verified | T5.9 | S |
| T7.2 | Animated explainer videos | model data, D-024 render page, owner's reference reels | short data-driven animations (factor space, regime gauge, P&L) rendered in code | Renders headless from fixtures; owner approves style against his reference videos | T5.7a | S, O review |
| T7.3 | TikTok account + API access | owner account | TikTok Content Posting API app approved; compliance checklist (finfluencer rules, AI-content labels) | Owner signs checklist; one private test post | T7.1 | owner + O |

## Out of scope (until a task says otherwise)
Real money or exchange keys · paid signals (needs a securities lawyer first) · new data vendors that cost money · sub-hour horizons (report §4) · more than 10 regime inputs.
