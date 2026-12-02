# Brief: D-048 (T5.8b paper track, T5.7a explorer, options snapshots): sonnet

**Mission (1 line):** Honestly validated risk-on/risk-off model + credible automated X account + clean business plan.
**How this serves it:** Gives a forward record and a visual "why" for the best unvalidated book. Adds no trials.

Read CLAUDE.md, DECISIONS D-012, D-037, D-040, D-041, D-047, D-048, then prereg/PREREG_v3.md (V3-H12 soft) and stack/confluence.py.

## Task 1: paper/v3_soft/ forward paper track (T5.8b)
- Write `paper/v3_soft/run.py`, run once per day on demand and idempotent per date. It rebuilds V3-H12 soft live:
  - Config = raw quant + logit macro, the in-split choice in all 45 splits.
  - Fit the logit on all pre-today data with the frozen code. No CPCV live.
  - Decide at the last fully closed daily bar. Settle at the next close with D-012/D-014/D-038 costs.
- Append to `paper/v3_soft/ledger.csv` (date, asset, weight, fill price, gross, costs, net, reason) and `paper/v3_soft/calls.csv` (same schema as reports/v3_h12_calls.csv).
- Never rewrite past rows. Start date is 2026-12-02. Record the code commit SHA in each row.
- Breakage checks, written to `paper/v3_soft/health.md`:
  - live weights equal the backtest function's weights on the same data (to 1e-9);
  - no NaN;
  - costs within 3× the backtest median.
- Tests: idempotence, no rewriting of past rows, and live equals backtest on a historical date.

## Task 2: Model Explorer (T5.7a)
Follow briefs/T5.7a-explorer-sonnet.md, with these changes:
- The book is V3-H12 soft. Show H11 raw and the equal-weight basket for comparison.
- "Today's state" per asset shows: the 4 trend votes, the crowding veto status, the macro context (−1/0/+1) with the input that drove it (VIX z, EPU z, GPR z, DFII10 Δ20, DXY Δ60, event flags), the gate result (held / blocked by macro / stopped), and a one-line reason.
- The reaction timeline marks blocked and stopped calls as well as entries and exits.
- The trade log comes from reports/v3_h12_calls.csv (soft) plus paper/v3_soft/calls.csv (forward rows, labelled "forward").
- Event windows: 2020-03, 2022, 2024-08, and the last 3 months.
- Add a benchmark panel with rows from reports/v3_h1*.md and v2_h9.
- Build the page with `paper/explorer/build.py --out <path>`. The output goes to /tmp/claude-0/-home-user-model-trading-/528f7fc4-cdee-58c9-97be-469617fecaba/scratchpad/explorer/index.html.
- Take Playwright screenshots at 1280 px and 390 px. Check there is no overflow and no NaN.
- Follow the design contract in the T5.7a brief, including the verbatim banner.

## Task 3: options snapshot collector (forward-only)
- Write `connectors/collectors/options_snap.py`:
  - Yahoo option chains (via yfinance if installed, else the query2 endpoint with default headers) for AMD, AVGO, CEG, CRWV, IREN, GLD, SLV: all expiries ≤ 90 days, every strike, with bid/ask/last/IV/OI/volume.
  - Deribit public API (`get_book_summary_by_currency`) for BTC and ETH options, plus DVOL.
- Write to `data/options_snaps/YYYY-MM-DD/<source>_<ticker>.parquet` with a `snapshot_utc` column. Running it twice on the same date makes a second timestamped file; never overwrite.
- Run it once now. Report row counts.
- Tests (offline, with fixtures): schema, and no overwrite.

## Acceptance
- `python3 -m pytest -q` passes (202 + new).
- The paper run for today writes its rows and health.md shows all checks pass.
- The explorer HTML and both screenshots exist.
- One options snapshot exists.
- No TRIAL_LOG change. Never commit data/ or the HTML.

## Constraints
- Do NOT touch: prereg/, DECISIONS.md, PLAN.md, STATUS.md, reports/, validation/ behaviour.
- Commit per step with prefixes `T5.8b:`, `T5.7a:` and `D-048:`. Do not push.
- Budget ≤ 90 min.

## Return
Paths, test results, today's paper positions with reasons, health check results, snapshot row counts, files changed, commits.
