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

---
# Spec v3 (frozen 2026-11-28) - PRIMARY. Replaces v2 (clock reset); v1 stays as shadow.
Validation that drove it (`reports/v2_validation_*.csv`, `reports/v2_voltarget.csv`):
- Hourly 2025-26, point-in-time top-30 by 30d $ volume, crypto only: Sharpe 1.93 (halves 1.89/1.97). Old fixed list was 1.19 (look-ahead).
- Funding (last 89 days): top-30 *received* ~1.5 bps/day; top-50 paid ~5.4 -> use top-30.
- Daily 2018-2026, dead coins included (CoinMetrics), 10 bps costs: Sharpe 0.73, 6/8 years positive, losing years 2021 (alt-season squeeze) and 2023. **Realistic long-run expectation: Sharpe ~0.7, not 1.8.**
- Vol targeting keeps Sharpe, cuts max drawdown ~-58% -> ~-35% at 20% target.
Rules:
- Universe at each signal: Bitget USDT crypto perps (excludes every contract Bitget flags isRwa=YES: stocks, ETFs, metals, oil), top-30 by trailing 30d dollar volume, >=60 days of history.
- Score / portfolio: identical to v2 (5 fixed-sign factors, hysteresis k=5 band=4, 25% partial rebalance), 1-bar delay, 24h hold.
- Sizing: multiply base weights by clip(0.20 / trailing-30d annualized strategy vol, 0.2, 2.0), vol taken from the same-rule backtest up to signal time.
- P&L counts 6 bps per unit turnover and Bitget funding paid/received while held.
- Kill/validate: 60 days -> stop if cum net <= 0; 120 days -> "validated" only if Sharpe >= 0.5 (long-history expectation ~0.7).

---
# Spec v4 (frozen 2026-11-28) - second fake-money track, low-vol only
Evidence (`reports/v4_grid.csv`, chosen on 2018-22 only): low-vol factor alone, dollar-neutral: Sharpe 1.09 (2018-22) / 0.56 holdout 2023-26 vs 5-factor 0.95 / 0.44; turnover 0.25 vs 0.59.
Factor diagnostics (`research/factor_diag.py`): low-vol IC t=10.1, positive all 8 years; momentum/trend negative IC long-run but removing them hurt P&L (diversifiers).
Rules: identical to v3 except score = low-vol factor only. Run: `python scripts/paper_trade_v3.py --factors lowvol --ledger v4_daily.csv`.
After 60 settled days compare v3 vs v4 on net Sharpe; keep both running until then.

---
# Spec v5 (frozen 2026-11-28) - traditional markets: cross-asset trend following (fake money)
Rules unchanged from Moskowitz-Ooi-Pedersen (2012): 20 ETFs (US/intl/EM/China stocks, Treasuries, credit, gold, silver, oil, gas, ag, base metals, REITs, USD, EUR, JPY);
long if 12-1 month return > 0 else short; each asset sized to 10% annual vol (60d EWMA); equal risk across assets; monthly rebalance; 5 bps per unit turnover.
Evidence (`research/tsmom.py`): 2008-2026 Sharpe 0.41 (halves 0.39/0.44), 14/19 years positive, maxDD -8%, corr to SPY 0.18; 2008 +1.5% (SPY -36%), 2022 +4.1% (SPY -18%).
Why: the crypto factor rules FAIL on stocks/ETFs (Sharpe -0.5, `reports/tradfi_summary.csv`). Crypto v3 and TSMOM are uncorrelated (-0.03); 50/50 equal-risk book Sharpe 0.86, maxDD -13% (2019-2026).
Run: `python scripts/paper_tsmom.py`. Ledger `paper/v5_tsmom_daily.csv`.
