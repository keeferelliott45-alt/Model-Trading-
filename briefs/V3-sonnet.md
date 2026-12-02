# Brief: V3-H10, H11, H12 — sonnet

**Mission (1 line):** Honestly validated risk-on/risk-off model + credible automated X account + clean business plan.
**How this subtask serves it:** It builds and tests the owner's macro + quant + confluence architecture exactly as registered.

The spec is prereg/PREREG_v3.md, and it is binding. Read it, then CLAUDE.md, DECISIONS D-038, D-040, D-041, D-046, and reports/research/data_sources.md for source URLs. If the spec and this brief conflict, the spec wins. Stop and report any ambiguity you cannot resolve; do not guess.

## Tasks (in order, one run each, no tuning after results)
1. **Data connectors.** Write `connectors/macro_v3.py`: GPR daily, EPU daily (FRED USEPUINDXD), FOMC decision dates (federalreserve.gov, all years back to 2016; hard-code with a source URL if it can't be scraped), CPI and payrolls release dates (ALFRED vintages of CPIAUCSL and PAYEMS), CFTC COT managed-money for gold and silver (disaggregated, publication date = the Friday release), FINRA short interest for AMD, AVGO, CEG, CRWV and IREN (with publication dates), plus sector proxies SMH and XLU via `connectors/layerab.yf_panel`. Reuse the existing VIX, DFII10, DXY and funding code in `connectors/layerab.py` / `regime/`. Cache under `data/v3/`. Use default HTTP headers.
   - If a source is unreachable or has no history for part of the sample, record the gap. If an input is missing, treat it as "veto off" or context 0. Never substitute another series, and list every gap in the report.
   - Tests: every input is lagged to its publication date (no lookahead), the FOMC flag is correct on known dates, and the COT knowledge date is the release Friday.
2. **V3-H10.** Write `regime/macro_context.py` (the `rules` and `logit` configs exactly as in the spec) and `scripts/run_v3_h10.py`. Append the TRIAL_LOG row `V3-H10` (2 configs) before writing `reports/v3_h10.md`.
3. **V3-H11.** Write `trend/quant_v3.py` (positioning veto, `raw` and `resid`) and `scripts/run_v3_h11.py`. Append the row `V3-H11` (2) before writing `reports/v3_h11.md`.
4. **V3-H12.** Write `stack/confluence.py` (`strict` and `soft`, the stop rule, call-level metrics) and `scripts/run_v3_h12.py`. Append the row `V3-H12` (2) before writing `reports/v3_h12.md`. Also write `reports/v3_h12_calls.csv` with one row per call: entry date, asset, side, quant reason, macro context reason, exit date, exit reason (signal/stop/time), P&L after costs.

## Harness (same as H9)
- CPCV with N=10 and k=2 (45 splits). Label horizon 8 calendar days for weekly books, embargo 30 days. periods_per_year=252.
- Costs: D-012/D-014/D-022, with `borrow_annual={"CRWV":0.03,"IREN":0.03,"default":0.005}`. Funding for BTC and ETH.
- Stress tests: costs ×2 and +1 day.
- DSR at N = trial_count after the append, PBO within each hypothesis, SPA against BTC and against 60/40.
- Benchmark rows: the equal-weight basket, and H9 trend from `data/v2_h9/trend_W.pkl` (re-costed on the same index).
- Every report header says: "Research only. No component has passed validation (D-037)."
- Every report table gives, per config: median split Sharpe, splits positive out of 45, costs ×2, +1 day, max drawdown, mean annual return, DSR, PBO, and correlation to the basket and beta-adjusted alpha (annualised intercept of a regression on the equal-weight basket). H12 adds calls/yr, hit rate, mean payoff per call, payoff ratio and stop-out rate.

## Acceptance test
- `python3 -m pytest -q` all pass (currently 168, plus your new tests).
- Three reports and the calls CSV exist with every number listed above.
- TRIAL_LOG has exactly 3 new rows (V3-H10, V3-H11, V3-H12) and `trial_count()` = 1,244.

## Constraints
- Do NOT touch: prereg/PREREG_*.md, DECISIONS.md, PLAN.md, STATUS.md, existing reports, paper/ and bot/. Do not change behaviour in existing modules; only add new parameters whose defaults keep it the same.
- Never commit data/.
- Commit per step with prefixes `V3-H10:`, `V3-H11:`, `V3-H12:` or `V3-data:`. Do not push.
- Budget: ≤ 3 h wall clock in total. Run long jobs in the background with checkpoints and poll. Kill processes by PID.

## Return format
- The three result tables, plus PASS/FAIL per config against the v1 §4 rules and the reason.
- The data gaps table (source, requested range, obtained range).
- Choices the brief left open, and any bugs you fixed.
- Files changed and commit SHAs.
