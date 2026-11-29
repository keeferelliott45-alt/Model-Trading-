# Cross-Asset Overreaction Trading System

Build spec: Phase 1-2 implemented (config-driven basket, fallback price connector, rolling regression decomposition, multi-horizon grid with FDR/Bonferroni correction).

```bash
pip install -r requirements.txt
python research/archive/run_backtest.py   # writes reports/phase2_report.md + grid_results.csv
```

Edit `config/basket.yaml` to change tickers, lookbacks, horizons.

## Phase 2 result (gate)
261 tests (11 assets x 4 lookbacks x 6 horizons). 16 raw-significant (~13 expected by chance); **0 survive FDR, 0 survive Bonferroni**. Raw-significant: 10 continuation, 6 reversion. ETH/BTC continuation at 5d is the most consistent pattern (0/4 folds positive for reversion) but does not survive correction. See `reports/phase2_report.md`.

## Phase 3 result (free positioning data)
Deribit funding-rate (BTC/ETH) added as a regressor and as a crowding filter: 144 tests, 6 raw-significant (~7 by chance), all continuation; **0 survive FDR/Bonferroni**. See `reports/phase3_report.md`. Whale-flow (paid/keyed APIs) not built — gate not justified by results.

## Research loop (hypothesis -> test -> new connector -> repeat)
`research/` + `connectors/sources/macro.py`: 59 free series (FRED rates/credit/liquidity/EPU, Caldara-Iacoviello GPR geopolitics, VIX/DXY/oil/copper/defense/semis, Fear&Greed, Deribit funding+DVOL, CoinMetrics exchange flows/MVRV/supply, stablecoin supply, CFTC managed-money COT). Every hypothesis tested is logged in `reports/ledger.csv` with global BH/Bonferroni correction.
- E1 crypto "after the move" event study (BTC/ETH x whale flow/MVRV/funding/sentiment/halving cycle): candidate = shock **continuation**.
- E2 walk-forward LightGBM on 280 features, 10 assets: **no OOS skill** (IC ~0).
- E3 replication of E1 on 19 other coins, BTC-neutral: 5d surges continue (+7.8% over 20d, p=0.0001, 17/19 coins). Survivorship-biased.
- E4 tradable test (long alt / short BTC, 40bps costs): positive but dominated by 2021/2024; 2025-26 negative.
- E5 regime split: edge present only when BTC > 200d MA.

## Information store (`data/info.db`, local; not committed)
Tables: `series` (683 numeric series), `snapshots` (option term/skew, strike magnets, Polymarket odds), `events` (headlines), `signals` (every call, win or loss), `hypotheses`, `ledger_tests`, `notes` (lessons/dead ends), `sources` (catalog + status + limits), `collector_runs` (health). Raw API payloads archived gz under `data/raw/`.
Live collectors capture what can never be backfilled: Deribit option book, Hyperliquid/Bitget/OKX funding+OI+basis, BTC order-book depth, Polymarket odds, mempool/Blockchair, headlines; daily CFTC TFF.
Run: `python scripts/collect.py --backfill && python scripts/seed_knowledge.py` (then hourly `python scripts/collect.py`).

## Hourly pooled model (E7) - Kaggle/G-Research pattern
`connectors/collectors/bars.py` (45 Bitget perps, 2.5y hourly) + `xsection/hourly.py` (27 continuous crypto perps, 38 features, market-neutral target, purged walk-forward, noise augmentation).
OOS IC 0.024 at 6h (t=4.0, n=1772) and 0.035 at 24h (t=3.3): first statistically real predictability found. Naive top/bottom-5 at 24bps full-turnover cost nets ~0. With turnover control/conviction filter: 6h k=3 maker cost Sharpe 0.3 (first half OOS) -> 2.2 (second half); 24h conviction-filtered at 6bps taker 0.4 -> 1.15. Config chosen from 72 tries; treat as hypothesis until forward-tested. Results: `reports/hourly_portfolio_grid.csv`.

## Scope-restricted results (BTC, ETH + target basket only)
- E8 BTC/ETH-only ablation (price / exchange-flow whale proxy / cycle / derivs / sentiment / macro): nothing significant (best perm p 0.07).
- E9 pooled daily basket model (11 assets): cross-sectional IC ~0; per-asset hits equal chance.
- E10 pooled hourly basket model (17 perps incl. stock/commodity proxies): 6h IC 0.024 (t=2.3) but ~0.5bps gross per rebalance; 24h/72h nothing.
Conclusion: with free data, no tradable predictor found on the target universe. The only real signal (E7 hourly pooled) lives in random alt coins, which are out of scope.

## E11 review (execution delay + reversal baseline + Kaggle-style target)
`reports/e11_review.csv`. Only the alt-pool 24h model survives a 1-bar delay: IC 0.035 (t=3.4), net +29-31bps per rebalance, Sharpe 1.5-1.8; plain reversal IC drops to 0.011 (insignificant). Every 6h config and every target-basket config is a same-bar/reversal artifact that vanishes with delay. Kaggle G-Research scored on weighted Pearson of 15-min residualized returns; our honest delay-adjusted Pearson is ~0.016-0.021 at 24h.

## E13/E14: research-driven blend + turnover-aware portfolio
E13 (`reports/e13_blend.csv`): LightGBM + Ridge + 5 fixed-sign literature factors (momentum, short-term reversal, trend, low-vol, illiquidity). Equal-weight blend has the highest IC (0.055, t=4.3) but top/bottom-5 daily turnover (~1.9) eats it.
E14 (`reports/e14_portfolio.csv`, 108 configs): hysteresis (hold names until they leave top/bottom 9) is best for every signal. Most robust: factor-only blend + hysteresis + 25% partial rebalance -> Sharpe 1.58 (H1 1.82 / H2 1.30), +21 bps/day net of 6bps/turnover, turnover 0.39/day, maxDD -19%. No ML fitting in that signal.
Paper trading: spec v2 (`paper/SPEC.md`, `paper/paper_trade_v2.py`, ledger `paper/v2_daily.csv`) is primary; v1 LightGBM (`paper/daily.csv`) runs as shadow.

## Validation of the factor strategy (v2 -> v3 -> v4)
- Point-in-time top-30 universe, crypto only (Bitget isRwa filter): hourly 2025-26 Sharpe 1.93 (halves 1.89/1.97).
- Funding: top-30 received ~1.5 bps/day over last 89 days.
- Long history 2018-2026, CoinMetrics daily incl. dead coins, 10 bps costs: 5-factor Sharpe 0.73; low-vol only 0.85 (holdout 2023-26: 0.44 vs 0.56). Realistic expectation ~0.6-0.8.
- Vol targeting: same Sharpe, max drawdown ~-58% -> ~-35%.
- Beta-neutral sizing and dropping momentum/trend both made it worse.
Fake-money paper tracks: v3 (5-factor, primary), v4 (low-vol only), v1 (LightGBM shadow). `paper/SPEC.md` has the frozen rules and kill criteria.
