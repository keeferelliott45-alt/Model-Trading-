# Layer F research synthesis (Opus, 2026-12-02)

This synthesises the four domain reports (layerF_A-D.md, written by Sonnet). It is research only, with no trial and no code.

## Answer
For **alpha**, Layer F is mostly narrative. As a **risk overlay**, it is real but small and testable. There is no free, point-in-time, basket-specific news history (A). The published event effects are decayed (pre-FOMC after 2015, PEAD), untradable at a 1-bar delay (day-1 gold, ETF news), contaminated by look-ahead (LLM headlines; memorisation explains about 37% of the effect per Gao-Jiang-Yan), or are risk premia rather than timing (Savor-Wilson) (C). The power calculations (B, C, D) agree: about 600 independent calls for ordinary significance and about 1,500-2,500 for the DSR hurdle at N=1,244. Discrete catalysts give 8-200 calls. **DSR 0.95 is not reachable for any Layer F feature on this history.**

## What is still worth one test
- The repo's own evidence: macro helps only as a veto (V3-H12 soft +0.12 over H11, inside noise), and a hard AND-gate is the worst structure (strict 0.29, DSR 0.013). An overlay that agrees with that evidence should shrink on conflict and do no hard gating.
- Inputs that the H10 continuous context does not already contain:
  - discrete shocks (GPR jump versus level);
  - vol-curve inversion (VIX/VIX3M), a new and free point-in-time input;
  - single-name earnings windows (EDGAR 8-K 2.02), new.
- The honest bar is drawdown and tail behaviour against the frozen base book, with effective n reported, and not a claimed edge.

## Overlap with existing work (flagged)
- FOMC/CPI/NFP flags, GPR level, EPU, VIX z and COT are already in `connectors/macro_v3.py` and V3-H10.
- The confluence gate is already V3-H12.
- Layer F reuses the dates and changes only the form: discrete events, plus a multiplier rather than c ∈ {−1,0,1}.

## Corrections to data_sources.md
- GDELT history is cheap: a few dollars per query, with 1 TB a month free. The blocker is setting up GCP billing, not cost.
- GPR sub-indices are monthly only.
- Finnhub's free news history is about 1 year.
- CME crypto futures have traded 24/7 since 2026-05-29 (reported, to be verified), so CME-gap features are dead.

## Parked (needs an owner name or a budget, no trial)
- GDELT theme share (GCP billing).
- Forward-only LLM headline ledger (API cost, forward test only).
- Options implied event move (ORATS about $399-599).
- BTC/ETH capitulation reversal, earnings-gap continuation, FOMC-cycle even weeks: alpha hypotheses with weak or decayed evidence.
