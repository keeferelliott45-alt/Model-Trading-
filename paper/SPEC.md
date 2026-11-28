# Paper-trading spec (frozen 2026-11-27, do not tune while live)

Model: `research/hourly.py` pooled LightGBM, exactly the E11 config that survived review.
- Universe: Bitget USDT perps from the top-45-by-volume list with >=6000 hourly bars and >=97% hourly coverage (same filter as validation).
- Target: 24h log return, demeaned cross-sectionally; features at hour t; **entry at close of t+1** (1-bar delay); exit 24h later.
- Training: all settled history, every 3rd hour, noise aug 0.05, 2 seeds averaged (0,1).
- Portfolio: long top-5 / short bottom-5 by prediction, equal weight +-0.2, one rebalance per day.
- Costs: 6 bps per unit of turnover (taker fee + slippage).

Backtest expectation (E11, OOS walk-forward, delay=1): IC ~0.035, net ~+29 bps per daily rebalance, Sharpe ~1.5.

Kill / promote rules (decided before any live data):
- After 60 rebalances: stop if cumulative net <= 0 OR mean daily IC <= 0.
- After 120 rebalances: mark the model "validated" only if net Sharpe >= 0.8 AND mean IC >= 0.015.
- Any code/param change resets the clock (new spec version).

---
# Spec v2 (frozen 2026-11-28) - factor blend + hysteresis (primary); v1 above keeps running as a shadow track

Source: E13/E14 (`reports/e14_portfolio.csv`). Chosen on worse-half Sharpe across 108 configs: OOS Sharpe 1.58 (H1 1.82 / H2 1.30), net +21 bps/day, turnover 0.39/day, maxDD -19%.
- Universe: same perp pool filter as v1.
- Score: equal-weight average of cross-sectional rank-z of 5 fixed-sign literature factors, computed at hour t:
  momentum (r168 - r24), short-term reversal (-r24), trend (mean sign of r24,r48,r96,r168), low-vol (-vol168), illiquidity (-dvol_z). No fitting.
- Portfolio: target long 5 / short 5 (+-0.2) with hysteresis: held names stay until they leave the top/bottom 9; then move only 25% of the way to target each day (w = 0.75*prev + 0.25*target).
- Entry at close of t+1, P&L over the next 24h, 6 bps per unit turnover, one rebalance per day.
Kill/promote: same thresholds as v1 (60 days: stop if cum net <= 0; 120 days: mark "validated" only if Sharpe >= 0.8).

**Paper trading only. No real money, no exchange keys, no order placement - ever, unless the owner explicitly changes this.**
