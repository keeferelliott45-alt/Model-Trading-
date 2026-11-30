# Pre-registration v2 — DRAFT (not signed, not in force)

Drafted 2026-11-30 after Layer C failed prereg-v1 at every horizon (D-032). v1 stays frozen and in force; v2 only adds new, pre-declared hypotheses. Nothing here may be run until the owner signs it and it is tagged `prereg-v2`.

## Carried over unchanged from v1
All of §1 (timing, CPCV, bootstrap, stress, holdout = none, primary metric), §3 kill criteria, §4 pass rules and portfolio gate, §5 disclosure. DSR trial count continues from the running total (1,213 + Layer A/B configs + every v2 config), never reduced.

## Why a v2
Layer C ranks coins correctly (out-of-sample rank IC 0.059–0.081, above the G-Research winners' ~0.03 live), but per-trade expected alpha over 6–24h is below the 38 bps no-trade band, so the book barely trades (12h, 6h) or loses to costs (24h). The open questions are execution cost, holding horizon and better inputs, not model architecture.

## Proposed hypotheses (owner chooses which to register)
| ID | Hypothesis | What changes vs v1 | Configs | Needs |
|---|---|---|---|---|
| V2-H1 | Execution venue/cost | Cost per fill = Hyperliquid's own published fee for the tier the owner would actually use, traded directly (not via a wallet front-end that adds its own fee), plus the same slippage and funding. Applies to all layers; reported side by side with the 9.5 bps v1 cost, never replacing it | 0 new strategy configs (cost scenario) | Owner confirms execution route; fee schedule verified from Hyperliquid's docs on the day of signing |
| V2-H2 | Weekly horizon for Layer C | Target = forward 168h residual rank; rebalance weekly; same features, models, seeds, band rule | 4 | none |
| V2-H3 | On-chain block for Layer A | Add 2 inputs (stays ≤ 10): BTC exchange net flow 7-day z-score and BTC MVRV z-score (CoinMetrics community, free) | 3 (same 3 model types) | none |
| V2-H4 | Positioning/whale block | Open-interest change and large-wallet flows as Layer C features | 4 | Paid or keyed data (OI history, whale flows); owner approves a data budget first |
| V2-H5 | Crowd sentiment | Daily crowd index from the T5.5 X List reader, tested as a contrarian/crowding feature | 2 | T5.5 built and ≥ 6 months of collected data |

## Rules for v2 trials
- Each hypothesis is evaluated with the v1 harness and v1 pass rules; failures are reported and posted like v1 failures.
- No hypothesis may be added, altered or re-run with different settings after its results are seen; a change needs v3.
- Configurations are appended to TRIAL_LOG before any card is written.

## Owner decisions needed before signing
1. Which of V2-H1…H5 to register.
2. V2-H1: the execution route the owner would really use.
3. V2-H4: data budget (if any).
