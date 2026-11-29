# DECISIONS.md — dated design choices (no re-litigating without owner OK)

## Accepted
- **D-001 (2026-11-29)** The research report is the source of truth for the plan; PLAN.md tasks trace to report sections.
- **D-002 (2026-11-29)** Fake money only. No exchange keys, no order placement. (Owner instruction 2026-11-28.)
- **D-003 (2026-11-29)** Every layer emits `timestamp, asset, signal, confidence`; stacking uses purged out-of-sample predictions only (report §4, Layer E).
- **D-004 (2026-11-29)** All experiments go through one validation harness (CPCV N=10 k=2, DSR with full trial count, PBO via CSCV, SPA, 10,000-path block bootstrap, stress suite) — report §3.
- **D-005 (2026-11-29)** Kill criteria written before results (report §4): DSR < 0.95 or PBO > 0.4 → do not deploy; paper Sharpe at day 90 < bootstrap 5th percentile → stop; drawdown > 1.5× bootstrap median max DD → cut to zero; Layer C rolling 60d IC < 0 for two consecutive months → disable Layer C; any data leak → public track-record reset.
- **D-006 (2026-11-29)** Existing paper tracks v1/v3/v4/v5 are retired (stopped by owner 2026-11-29). A new 90-day track starts only after T3.6 passes.
- **D-007 (2026-11-29)** Bot posts model state and research, never instructions; carries X's "Automated" label; link only in bio/pinned post; 30 days silent before going public (report §5).

## Open — need owner decision (proposed default in bold)
- **D-OPEN-1 Holdout.** Report wants the last 9–12 months untouched, but every month through Nov 2026 has already been examined in ~1,180 logged trials. Options: (a) **treat the 90-day forward paper track as the only true holdout and say so publicly**; (b) declare Dec 2025–Nov 2026 the holdout anyway (contaminated). Recommend (a).
- **D-OPEN-2 Costs and venue.** Report: 9.5 bps per fill on Hyperliquid via Phantom (19 bps round trip). Repo used Bitget data at 6 bps. Proposal: **9.5 bps everywhere; Hyperliquid prices for the paper track; Bitget hourly history for research where Hyperliquid history is too short** (HL candle endpoint returns limited history).
- **D-OPEN-3 Report statements the repo cannot confirm.** The report mentions a failed "pairs" test and a failed "Hyperliquid carry" test; the repo has no pairs test and the carry/funding test used Deribit (H3). The report's "~-2%/90-day paper result" was a 90-day backtest replay shown in the 3D view, not a live paper track (live tracks ran ~1 day). Proposal: **TRIAL_LOG records what the repo shows; these items are noted as report errata.**
- **D-OPEN-4 Folder name.** `/data` = connector code per the brief, but `data/` currently holds 147 MB of downloaded datasets. Proposal: **rename the dataset folder to `datastore/` (gitignored)** in T1.1.
- **D-OPEN-5 Open-interest history for Layer A/C.** No free long OI history is reachable from this environment (Binance HTTP 451, Bybit 403, Coinalyze needs a key). Proposal: **start without OI; snapshot HL/OKX/Bitget OI hourly from now; add OI only if a key or enough history appears** (parking lot).
- **D-OPEN-6 Layer B universe.** Report: "all 11 assets" (BTC, ETH, CRWV, MU, AMD, AVGO, CEG, FCX, GLD, SLV, DLR). Existing trend work used 20 cross-asset ETFs (Sharpe 0.41, 2008–2026). Proposal: **11-asset basket as the traded Layer B; the 20-ETF version kept as a benchmark/diversifier sleeve only if it passes the harness.** Note CRWV (2025 IPO) has short history.
- **D-OPEN-7 Trial count for DSR.** ~1,180 logged configurations (see prereg/TRIAL_LOG.md), many highly correlated. Proposal: **report DSR at both N=1,180 (conservative) and an effective N from clustering trial return series.**
- **D-OPEN-8 X handle and residency facts.** Bio must name who runs the bot (report §5). Need the owner's chosen human handle. Compliance section assumes residence Germany, citizenship Canada (owner's brief).
