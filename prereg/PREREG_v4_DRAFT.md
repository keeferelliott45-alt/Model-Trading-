# Pre-registration v4 DRAFT: Layer F events/catalyst overlay (NOT SIGNED)

Draft written by Opus, 2026-12-02. Proposed as D-049. Nothing is built until the owner signs this.

Research: `reports/research/layerF_{A,B,C,D,synthesis}.md`.

## Scope
This is additive to Layers A-E. Layers v1-v3 stay frozen, and so does the V3-H12 soft paper track (rules at 8902992).

It needs a PLAN.md change: a new folder `events/`, Layer F.

The common rules, costs (D-012/D-014/D-022/D-038), CPCV, stress tests and §4 pass rules of v1 apply unchanged. The weekly harness is the one used in v3: CPCV with N=10 and k=2, 45 splits, label 8 days, embargo 30 days. The D-040 per-side cap and the D-041 short rules are applied after the overlay.

Trials: 3 configs, which takes N from 1,244 to **1,247**. N is never reduced. An effective-N DSR is shown only as a labelled sensitivity.

## Inputs (frozen; each lagged to the first bar on which it is known; filled at close t+1)
| id | event | definition | direction d[a] | active window | source | new? |
|---|---|---|---|---|---|---|
| E1 | scheduled | FOMC decision, CPI release, NFP release (all assets); earnings release, EDGAR 8-K Item 2.02 acceptance time (that name only) | none (size only) | the bar whose next close spans the event | `macro_v3.fomc_dates/release_dates`; SEC EDGAR | earnings new |
| E2 | GPR shock | s_t = (GPR_t − median_20d) / MAD_252d > 2 | GLD, SLV +1; BTC, ETH, AMD, AVGO, CEG, CRWV, IREN −1 | 5 trading days from first known bar | `macro_v3.gpr_daily` (not point-in-time, revised; disclosed) | form new |
| E3 | vol-curve inversion | VIX / VIX3M > 1.0 (structural threshold, not fitted) | risk names −1; GLD, SLV 0 | while true | FRED VIXCLS, VXVCLS | new |

Catalyst state f[a,t] = clip(Σ d[a] over active E2/E3, −1, +1).

## Confluence, numerically
Base weight w[a,t] is the V3-H12 soft book. The multiplier is m[a,t]:
- f = −sign(w), conflict: m = 0.
- f = +sign(w), agreement: m = 1.0 in `shrink`, or 1.5 in `sym`.
- E1 window: m × 0.5.
- Otherwise, m = 1.

The final weight is w × m, then the D-040 cap and the D-041 rules are applied. There are no other knobs. The values 0, 0.5 and 1.5 are fixed here and never searched.

## Hypotheses
- **F-H13 overlay (2 configs: `shrink`, `sym`).** The overlaid book against the frozen H12 soft base on identical splits and costs.
- **F-H14 standalone (1 config).** The book holds f[a,t] × the 10%-vol weight only while an E2/E3 event is active. It logs Layer F's own skill.

## Metrics (in addition to the v3 table)
- Paired Δ median split Sharpe versus base, and the number of splits with Δ > 0.
- Δ max drawdown, and Δ worst-5% weekly return.
- Raw and effective event calls, using average uniqueness.
- corr(f, H10 c). If |corr| > 0.7, the result is labelled "duplicate of H10".

## Pass / fail
- **Overlay "useful as a risk rule"** (adoptable like D-041, with no edge claim) requires all of:
  - §4 rules 1-5 pass on the overlaid book;
  - Δ > 0 in at least 27/45 splits;
  - Δ max drawdown ≤ 0;
  - effective calls ≥ 150.
- **"Edge":** DSR ≥ 0.95 at N = 1,247 (D-037). This is expected to be unreachable.
- If effective calls < 150, the result is reported as **"untestable at this sample"**, not as pass or fail.
- Every report header states: "Research only. No component has passed validation (D-037)."

## Realistic expectation (stated before data)
- The most likely outcome is that the max drawdown improves slightly and the median split Sharpe barely changes (|Δ| < 0.1).
- `sym` is likely to do worse than `shrink`, because upsizing adds variance.
- F-H14 is likely to fail or be untestable.

## Open items for the owner
1. SEC EDGAR requires a contact email in the User-Agent. Approve a contact string, or drop earnings from E1.
2. Sign this draft, or edit it. The parked items in the synthesis need to be named before any of them runs.
