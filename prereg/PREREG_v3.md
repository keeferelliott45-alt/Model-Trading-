# Pre-registration v3: macro + quant + confluence gate (signed 2026-12-02, D-046)

The owner approved this in so many words: "OK macro + quant + gate". The source is the owner's model architecture note (options overreaction / cross-asset model). v1 and v2 stay frozen. Everything below is fixed before any data is looked at. The rules, CPCV, costs, stress tests and §4 pass rules are carried over from v1. DSR trial count continues from N = 1,238 and is never reduced. Nothing here can be called validated below DSR 0.95 (D-037).

Basket: BTC, ETH, CRWV, AMD, AVGO, CEG, GLD, SLV, IREN (D-038). An asset joins after 252 rows of history, with no backfill. The risk-on names are every asset except GLD and SLV. Rules applied: D-040 book fix and D-041 short cap. Benchmarks: the equal-weight basket, H9 "trend" (monthly), and 60/40 BTC/GLD.
Out of scope for v3:
- the options layer (the owner has not answered on data budget);
- LLM theses (forward-only, cannot be backtested because the LLM knows the history);
- GDELT tone (only a rolling 3-month API is free; full history needs BigQuery billing).

## V3-H10: Macro context layer (2 configs)
Daily inputs, each lagged to the date it was first known:
- GPR daily (Caldara-Iacoviello), z-score over 252 days. It is not point-in-time; that is disclosed.
- EPU daily (FRED USEPUINDXD), z-score over 252 days.
- VIX z-score over 252 days.
- DFII10, 20-day change.
- DXY, 60-day change.
- FOMC decision days (federalreserve.gov), CPI and payrolls release days (ALFRED release dates).

Output: context c[a,t] ∈ {−1, 0, +1}.
- `rules`:
  - risk names: −1 if VIX z > 1 or EPU z > 1. Otherwise +1 if VIX z < 0 and EPU z < 0 and DFII10 Δ20 ≤ 0. Otherwise +1 on the day before an FOMC decision for equities (Lucca-Moench). Otherwise 0.
  - GLD/SLV: +1 if GPR z > 1 or DFII10 Δ20 < −0.25. Otherwise −1 if DFII10 Δ20 > +0.25 and DXY Δ60 > 0. Otherwise 0.
- `logit`: the same inputs plus event flags. A logistic model per asset group predicts sign(forward 5-day return), fitted on train rows only. The output is +1 if p > 0.55, −1 if p < 0.45, else 0.

Tested standalone: the book holds c × 10%-vol weights, rebalanced weekly.

## V3-H11: Quant layer (2 configs)
The Layer B trend rule on the basket, rebalanced weekly with 25% hysteresis and a 10% vol target, plus:
- Positioning veto:
  - no new longs in GLD/SLV when the CFTC COT managed-money net long z (156-week) > 2;
  - no new shorts in equities when FINRA days-to-cover z (2 years) > 2;
  - no new BTC/ETH longs when the 7-day funding z (252d) > 2.
  - Each input is used only after its publication date.
- `raw`: trend on raw prices.
- `resid`: trend on residual returns versus a sector proxy (AMD, AVGO, CRWV vs SMH; CEG vs XLU; IREN vs BTC and SMH; ETH vs BTC; BTC, GLD, SLV raw). Betas are 252-day rolling, through t only.

## V3-H12: Confluence gate (2 configs)
- Input: the better H11 quant config by median split Sharpe and the better H10 macro config. That choice is made inside each split, on train rows only.
- `strict`: hold the quant position only when sign(quant) = c.
- `soft`: hold it unless c = −sign(quant).
- Every open call carries a stop: exit when the loss from entry exceeds 2 × σ_20d × √5. There is no re-entry until the quant sign flips or 5 days pass.
- Extra metrics: calls per year, hit rate, mean payoff per call, payoff ratio, stop-out rate.

## Rules
- Each TRIAL_LOG row is appended before its report is written.
- Run once each. Nothing is changed after results are seen.
- Order: H10, then H11, then H12.
