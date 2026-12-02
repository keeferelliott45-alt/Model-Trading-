# Brief: F1 Layer F research (events/catalyst layer) — sonnet ×4, one domain each

**Mission (1 line):** Honestly validated risk-on/risk-off model + credible automated X account + clean business plan.
**How this subtask serves it:** It decides whether a discrete event/catalyst layer (Layer F) is a real, testable signal or mostly narrative, before any spec or code.

Research only. Write no code, run no backtest, append no TRIAL_LOG row, and edit no file except your own output file.

## Read first (all agents)
- `reports/research/data_sources.md`. This is the survey already done; do not repeat it. Add only what is new or corrects it.
- `prereg/PREREG_v3.md`, `reports/v3_h10.md`, `reports/v3_h12.md`. The repo has already tested the following, so you must say how anything you propose differs from it:
  - a continuous macro context score: GPR, EPU, VIX z, DFII10, DXY and FOMC/CPI/NFP flags;
  - a soft/strict confluence gate.
- `connectors/macro_v3.py` (function list only). It already holds GPR daily, EPU daily, FOMC/CPI/NFP dates, CFTC COT, FINRA short interest and funding.

Basket: BTC, ETH, CRWV, AMD, AVGO, CEG, GLD, SLV, IREN. The decision runs daily or weekly. Fake money only.

## Your domain (the prompt tells you which letter)
- **A. News/geopolitical event scoring.** Cover what funds and macro/vol desks actually use:
  - GDELT (event DB versus GKG tone; history; BigQuery cost);
  - GPR (already in the repo; its sub-indices: threats versus acts, country GPR);
  - RavenPack, Bloomberg/LSEG news analytics;
  - free alternatives: Alpha Vantage news, Finnhub, NewsAPI, FMP news, EventRegistry;
  - LLM headline scoring.

  For each, give cost, latency, history depth, whether it is point-in-time, coverage of oil/Middle East, Fed, chips/AI and crypto, and known limitations.
- **B. Economic/macro calendar and positioning.** Cover:
  - the Fed calendar and speeches, ECB/BoJ;
  - FRED/ALFRED series not already in the repo;
  - CFTC COT (already in the repo; say what is unused, e.g. crude, which no basket asset tracks);
  - options-implied event risk:
    - term-structure kinks around known dates;
    - the "implied event move" method (straddle across the event minus the ex-event variance);
    - Deribit DVOL;
    - VIX futures and the VIX9D/VIX ratio;
  - earnings dates for AMD, AVGO, CEG, CRWV and IREN (point-in-time sources);
  - crypto-specific scheduled events (token unlocks, ETF flows, CME gaps).

  Flag every duplicate of repo data.
- **C. Prior art: does event/news information predict returns out of sample?** Rate the strength of the out-of-sample, after-cost evidence for each of the following, using peer-reviewed and practitioner sources:
  - the pre-FOMC drift (Lucca-Moench), including its post-2015 decay;
  - announcement-day premia (Savor-Wilson);
  - GPR and asset returns (Caldara-Iacoviello; gold);
  - news-sentiment alpha (Tetlock; RavenPack studies; decay after publication);
  - geopolitical shocks and oil/gold;
  - crypto event studies (halving, ETF approval, unlocks);
  - post-earnings-announcement drift (PEAD) decay;
  - LLM-on-headlines papers (Lopez-Lira & Tang 2023 and their replications or critiques).

  Be blunt where the evidence is weak, decayed or in-sample only. Give effect sizes in bps or Sharpe, with the sample period.
- **D. Confluence-gate structure and validation.** Cover:
  - literature and practice on combining signals: AND-gates versus weighted sums versus regime-conditional sizing; meta-labelling (López de Prado); conditional/overlay sizing;
  - how gates overfit: threshold mining, and the extra degrees of freedom per gate;
  - how to count gate configs in the DSR trial count;
  - the sample-size problem: rare events mean few calls, so the variance of the call-level Sharpe is large. Give the minimum number of events for a meaningful test (power calc). For example, how many independent catalyst-calls are needed to detect a 0.1% mean per call with a hit rate around 55%?
  - how to validate an overlay with CPCV when events cluster in time;
  - recommendations specific to this repo, where DSR at N = 1,244 is already the binding constraint.

## Output
Write `reports/research/layerF_<letter>.md`, 1-2 pages, with these sections:
1. Findings, as bullets with a source URL each.
2. A table: source/method | cost | history | point-in-time? | latency | already in repo? | realistic signal value (none/weak/moderate) and why.
3. The 3 most testable candidate features for a 9-asset basket at daily/weekly frequency, each with its exact definition and its data source.
4. Honest verdict: 3 lines.

Do not commit. Return a 10-line summary.
