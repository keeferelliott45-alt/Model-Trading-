# Pre-registration v2 — DRAFT (not signed, not in force)

Drafted 2026-11-30 after Layer C failed prereg-v1 at every horizon (D-032). v1 stays frozen and in force; v2 only adds new, pre-declared hypotheses. Nothing here may be run until the owner signs it and it is tagged `prereg-v2`.

## Status at drafting (2026-11-30; committed as-is per D-037)
**Nothing has passed.** Every layer tested under the signed prereg-v1:

| Layer | Configs | Best result | Per-layer rules (5) | Verdict |
|---|---|---|---|---|
| C alt-pool ranking, 24h | LGBM, CatBoost, MLP, blend | MLP median split Sharpe 0.16, 25/45 positive | 3-4 of 5 (fails ≥27 positive) | FAIL |
| C, 12h | same 4 | medians 0.00, ≤15/45 positive | few | FAIL |
| C, 6h | same 4 | ≤3/45 positive (band blocks trades) | few | FAIL |
| C, all 12 configs | PBO 0.52 | | | FAIL |
| A regime gate | HMM-2, HMM-3, logistic ×2 | best −0.80 (scaling hurts) | 0 of 5 | FAIL |
| B trend, 11-asset basket | traded config | median split Sharpe 0.71, 38/45, 0.58 at costs ×2, 0.81 at +1 day | 4 of 5 (PBO 0.50) | FAIL |
| B, 20-ETF | benchmark | 0.33, 42/45 | 4 of 5 | FAIL |
| D factor blend | 5-factor, low-vol | 0.32 median; negative at costs ×2 | reported only | excluded by design |

Before prereg-v1, 1,178 configurations were tried; total trials at drafting 1,219.

**The gate is out of reach at this history length.** Portfolio gate = DSR ≥ 0.95 at N = 1,219 (never reduced). Annual Sharpe required (normal returns):

| History | N = 1,219 | N = 20 | N = 1 |
|---|---|---|---|
| 2.3 years (Layers C, D) | 3.3 | 2.3 | 1.1 |
| 5.5 years (Layer A) | 2.1 | 1.5 | 0.70 |
| ~9 years (Layer B basket) | 1.65 | 1.2 | 0.55 |
| 20 years | 1.1 | 0.8 | 0.37 |

Realistic honest strategies land at Sharpe 0.4–0.9 (report §3); the best layer here is ~0.7 over ~9 years. More trials raise the bar only with the logarithm of N; history length is the binding constraint. A weekly Layer C test on 2.3 years of hourly data can pass per-layer rules but cannot pass the gate. **V2-H2 and V2-H3 are research only (D-037): they cannot close a gap of this size.**

## Carried over unchanged from v1
All of §1 (timing, CPCV, bootstrap, stress, holdout = none, primary metric), §3 kill criteria, §4 pass rules and portfolio gate, §5 disclosure. DSR trial count continues from the running total (1,213 + Layer A/B configs + every v2 config), never reduced.

## Why a v2
Layer C ranks coins correctly (out-of-sample rank IC 0.059–0.081, above the G-Research winners' ~0.03 live), but per-trade expected alpha over 6–24h is below the 38 bps no-trade band, so the book barely trades (12h, 6h) or loses to costs (24h). The open questions are execution cost, holding horizon and better inputs, not model architecture.

## Proposed hypotheses (owner chooses which to register)
| ID | Hypothesis | What changes vs v1 | Configs | Needs |
|---|---|---|---|---|
| V2-H1 (deferred, D-037; 9.5 bps Phantom placeholder) | Execution venue/cost | Cost per fill = Hyperliquid's own published fee for the tier the owner would actually use, traded directly (not via a wallet front-end that adds its own fee), plus the same slippage and funding. Applies to all layers; reported side by side with the 9.5 bps v1 cost, never replacing it | 0 new strategy configs (cost scenario) | Owner confirms execution route; fee schedule verified from Hyperliquid's docs on the day of signing |
| V2-H2 | Weekly horizon for Layer C | Target = forward 168h residual rank; rebalance weekly; same features, models, seeds, band rule | 4 | none |
| V2-H3 | On-chain block for Layer A | Add 2 inputs (stays ≤ 10): BTC exchange net flow 7-day z-score and BTC MVRV z-score (CoinMetrics community, free) | 3 (same 3 model types) | none |
| V2-H4 | Positioning/whale block | Open-interest change and large-wallet flows as Layer C features | 4 | Paid or keyed data (OI history, whale flows); owner approves a data budget first |
| V2-H5 | Crowd sentiment | Daily crowd index from the T5.5 X List reader, tested as a contrarian/crowding feature | 2 | T5.5 built and ≥ 6 months of collected data |

## Rules for v2 trials
- Each hypothesis is evaluated with the v1 harness and v1 pass rules; failures are reported and posted like v1 failures.
- No hypothesis may be added, altered or re-run with different settings after its results are seen; a change needs v3.
- Configurations are appended to TRIAL_LOG before any card is written.

## Owner decisions so far (D-036, D-037)
- Register V2-H2 and V2-H3 as research only. V2-H4 rejected (no data budget). V2-H5 gated on its 6-month rule. V2-H1 deferred until any real-capital decision.
- Still needed: owner signature on this v2 before any v2 trial runs.
