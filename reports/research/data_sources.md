# Data source survey for macro / options layers

Date of survey: 2026-12-02. Basket: BTC, ETH, CRWV, AMD, AVGO, CEG, GLD, SLV, IREN. Daily decisions. Need point-in-time (PIT) history, ideally from 2016 or earlier.

Method and caveats: every fact below came from a web search or page fetch in this session; the URL is next to it. Search snippets were sometimes secondary or vendor marketing; where a figure was not confirmed on the vendor's own page it is marked "unverified". Prices change; re-check before buying. PIT means "values as they were known at the time, no revision or back-fill". Where a vendor does not say, I wrote "unknown", not "yes".

Basket-specific warning (my inference, not from a source): CRWV and IREN are recent listings and CEG was spun out in 2022, so no vendor can give them history from 2016. I did not look up listing dates; confirm before relying on this. For those names, long-history work must use the sector or ETF proxies (e.g. SPY/QQQ/XLU/GDX) or pooled cross-asset signals.

---

## 1. Options on equities and ETFs

| Provider | What it gives | History start | PIT? | Free tier / cost | API | Fit |
|---|---|---|---|---|---|---|
| OptionMetrics IvyDB US | EOD option prices, implied vols, sensitivities, volatility surface; covers ETFs and ADRs. [OptionMetrics](https://optionmetrics.com/united-states/), [HBS](https://www.library.hbs.edu/Find/Databases/OptionMetrics-Ivy-DB) | Jan 1996 ([SFU/WRDS listing via search](https://databases.lib.sfu.ca/record/61245145230003610/Option-Metrics-Ivy-DB-(WRDS)), [HBS](https://www.library.hbs.edu/Find/Databases/OptionMetrics-Ivy-DB)) | Unknown (daily EOD snapshots; vendor does not state a PIT policy in sources I saw) | Paid; usually via university WRDS. Direct price unverified | WRDS SQL/Python; no public REST API found | Backtest (best academic standard) |
| Cboe DataShop | EOD option quotes, EOD summary (OHLC, volume, VWAP, open interest), theoretical values, trades, open/close volume. [DataShop EOD summary](https://datashop.cboe.com/end-of-day-options-summary) | Optsum for index options 2005 to 9/30/2019 per same page; a Waters article says quote and trade data from 2004 ([Waters](https://www.waterstechnology.com/node/2480005)). Equity-option EOD start: unverified | Unknown | Paid; no list price found. Academic discount 50%, $500 minimum ([academic discount](https://datashop.cboe.com/academic-discount)) | Downloads (file); API unverified | Backtest |
| ORATS | Full EOD chain, greeks, IVs, ~6,000 symbols, delisted tickers included, captured 14 min before close. [ORATS data API](https://orats.com/docs/historical-data-api), [near-EOD](https://orats.com/near-eod-data) | 2007-01-01 (same pages) | Unknown (snapshots taken at a fixed time daily, which is PIT in practice; vendor does not use the term) | Conflicting prices: near-EOD page shows $99/mo recurring and $599 one-time backfill from 2007; llms.txt shows Delayed from $199/mo ([ORATS search results](https://orats.com/llms.txt)). Verify | REST `api.orats.io/datav2` with token | Backtest and live. Does not supply underlying stock prices |
| Massive (formerly Polygon.io) | Options trades, quotes, aggregates, snapshots. [Massive options](https://massive.com/options) | Conflicting: "10+ years historical trades, 2.5 years quotes" on the $1,999/mo business plan ([business-options](https://massive.com/business-options)); a dev.to review says options tick data starts 2020 and is incomplete ([DEV](https://dev.to/pickuma/polygonio-api-review-querying-18-billion-market-data-points-with-one-http-request-23n3)). Treat as unverified | Unknown | Individual plan options tiers unverified; third-party lists suggest $29-$199/mo for stocks ([QVeris](https://qveris.ai/guides/polygon-pricing-optimized/)) | REST + flat files | Live and short backtests only; not 2016-quality for options |
| Tradier | Brokerage API; options chains and history for LISTED contracts | Historical data not available for expired options ([Tradier docs](https://docs.tradier.com/docs/historical-data)) | n/a | Real-time needs a Tradier brokerage account ([search summary](https://docs.tradier.com/docs/historical-data)) | REST | Live-only; useless for backtests |
| Yahoo Finance (yfinance) | Current option chain snapshot, delayed | None (no history; from secondary sources only, no official doc found: [market-quant notes](https://market-quant.gitbook.io/home/api-reference/data-providers/yahoo-finance-library)) | n/a | Free, unofficial, rate-limited | Unofficial | Live-only. Snapshots only become a history if we collect them ourselves from now on |
| Cboe free put/call ratios | Total/index/equity put-call ratios and volume | Equity put/call 11-01-2006 to 10-04-2019 on the free page ([Cboe historical data](https://cboe.com/us/options/market_statistics/historical_data/)); later days on [daily statistics](https://www.cboe.com/us/options/market_statistics/daily/) | Likely yes (daily stats are not restated; not stated by Cboe, so unknown) | Free; Cboe says no responsibility for accuracy | Files (.xls/.csv); no API found | Backtest, market-wide only. No per-name data for the basket |

Free per-name option history: none found that is credible. Cheapest honest path: buy the ORATS backfill (2007+) once (about $399-$599, unverified), then collect daily snapshots ourselves forward.

## 2. Crypto options

| Provider | What it gives | History start | PIT? | Free tier / cost | API | Fit |
|---|---|---|---|---|---|---|
| Deribit public API | `public/get_volatility_index_data` (DVOL candles, `currency` param required). [Deribit docs](https://docs.deribit.com/api-reference/market-data/public-get_volatility_index_data) | DVOL start via API: unverified. Tardis lists its DVOL stream from April 2021 ([Tardis Deribit](https://docs.tardis.dev/historical-data-details/deribit)) | Unknown. Index candles are computed, not restated, in practice, but not documented | Free, no key for public methods (my reading of docs; key requirement not confirmed) | REST/WebSocket | Backtest for DVOL from its start; live. Per-instrument option history is NOT in the public API for old dates |
| Tardis.dev | Tick-level Deribit data incl. all options | Deribit data since 2019-03-30; options_chain CSV since 2020-03-01; options mark price since Oct 2019 ([Tardis](https://docs.tardis.dev/historical-data-details/deribit)) | Yes in the sense that it is recorded raw market data (my inference; not a vendor claim) | First day of each month downloadable without a key ([Deribit insights](https://insights.deribit.com/?p=7828)); trial exists ([billing FAQ](https://docs.tardis.dev/faq/billing-and-subscriptions)). Price tiers: unverified | REST, CSV, client libs | Backtest (from 2019 only) |
| Amberdata | Options trades/OHLCV, DVOL, level-1 quotes | Own pages disagree: 2018-08-13 ([Deribit page](https://amberdata.io/deribit-market-data)) vs 2019-04-01 ([AD Derivatives](https://amberdata.io/ad-derivatives)) | Unknown | Enterprise; third-party says $1.5K-$15K+/mo ([Sharpe](https://www.sharpe.ai/compare/sharpe-vs-amberdata)), unverified | REST | Backtest, expensive |
| Laevitas | IV history, open interest by strike, volume by strike | "5+ years" per a third-party profile; Premium tier 1 year ([NexusFi](https://nexusfi.com/d/data-providers/laevitas/)) | Unknown | Free $0 (no API), Premium $50, Enterprise $500/mo with API historical ([NexusFi](https://nexusfi.com/d/data-providers/laevitas/), [landing](https://laevitas-landing.pages.dev/)) | REST (enterprise) | Backtest if enterprise; otherwise live view |

Note: no crypto option history exists before 2018-2019 in any source above, so crypto-options features cannot meet the "2016 or earlier" target. BTC futures funding and spot are the only long crypto history.

## 3. Geopolitical / news event scoring

| Provider | What it gives | History start | PIT? | Free / cost | API | Fit |
|---|---|---|---|---|---|---|
| GDELT 2.0 | Events + Global Knowledge Graph (themes, tone, GCAM), updated every 15 minutes | 2.0 streams begin 2015-02-19; backfile to 1979 was announced for 2015 in the older GDELT 1.0 format ([GDELT blog](https://blog.gdeltproject.org/gdelt-2-0-our-global-world-in-realtime/)) | Mostly yes for 15-min files as published; whether old files were reprocessed: not found (unverified). Source-domain coverage grows over time, which biases tone counts | Free; BigQuery query costs unverified | File lists, BigQuery | Backtest from 2015 (coverage drift risk); live |
| Caldara-Iacoviello GPR index | Newspaper-count geopolitical risk index; monthly Excel/Stata, refreshed monthly | Recent index from 1985; historical index 1970-1984 merged ([GPR page search](https://www.matteoiacoviello.com/gpr.htm), [country page](https://www.matteoiacoviello.com/gpr_country.htm), [Fed note](https://www.federalreserve.gov/econres/notes/feds-notes/the-effect-of-the-war-in-ukraine-on-global-activity-and-inflation-accessible-20220527.htm)). Daily series: Fed note says daily; download link not confirmed by me | Unknown, probably no (full-sample series re-downloaded each month; site asks to cite download date). Needs our own vintage archive | Free | File download | Backtest with a lag/vintage caveat; live |
| Economic Policy Uncertainty (Baker-Bloom-Davis) | Newspaper-based EPU; daily US series on FRED (USEPUINDXD) | Daily/monthly from 1985 ([ALFRED release page](https://alfred.stlouisfed.org/release?rid=279)); pre-1985 monthly in the paper ([Hoover](https://www.hoover.org/research/measuring-economic-policy-uncertainty)) | FRED/ALFRED can hold vintages (ALFRED lists the release), so potentially yes; per-series vintage depth not checked | Free; FRED says copyrighted ([FRED](https://fred.stlouisfed.org/graph/?id=USEPUINDXD)) | FRED API | Backtest; live |
| Event Registry (NewsAPI.ai) | News and event archive, tokens metered | Index since 2014 ([plans](https://newsapi.ai/plans)) | Unknown | 2,000 free searches; whether archive is free: unclear; paid from about $90/mo (third-party, [Event Registry search](https://research.eventregistry.org/plans)) | REST | Backtest from 2014, but re-scoring needs our own NLP |
| RavenPack | Event/sentiment analytics per entity with millisecond timestamps | 2000 ([WRDS](https://wrds-www.wharton.upenn.edu/pages/about/data-vendors/ravenpack/)) | Vendor/WRDS describe point-in-time records ([WRDS announcement](https://wrds-www.wharton.upenn.edu/pages/data-announcements/now-available-enhanced-news-and-data-analytics-by-ravenpack)); marketing claim | Paid; no price found; WRDS access via institution | WRDS / vendor feeds | Backtest, the gold standard here, paywalled |
| Dow Jones (Newswires / Factiva) | News archive | Archive offered via AWS Data Exchange with 5 years of articles ([A-Team](https://a-teaminsight.com/dow-jones-offers-access-to-newswire-archive-via-aws-data-exchange/?brand=dmi)); an older release says 20 years ([Finextra](https://www.finextra.com/pressarticle/11188/dow-jones-news-archives-for-algorithmic-trading-offers-20-years-of-market-info)) | Unknown | Enterprise; no price; text-mining and archive-storage limits in licence ([Cision DJ terms](https://www.cision.com/legal/service-appendices/dowjones/)) | Developer platform | Backtest only with negotiated licence |
| NewsAPI.org | Headlines/articles | Developer plan: about 1 month back, 24h delay, dev use only ([NewsAPI pricing](https://newsapi.org/pricing), [DEV](https://dev.to/hassann/top-10-free-news-apis-for-developers-5fg8)); Business $449/mo with 5-year search (third-party) | No | Free dev tier unusable for production | REST | Live-only (free); not for backtest |

## 4. Economic and central-bank calendars

| Provider | What it gives | History start | PIT? | Free / cost | API | Fit |
|---|---|---|---|---|---|---|
| Federal Reserve FOMC calendars | Meeting dates, statements, minutes. Page covers 2021-2027 (2027 tentative); older in a separate historical-materials page ([Fed](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm)) | Pre-2021 dates: link exists, not fetched (unverified) | Yes for dates (published schedule); 2027 dates tentative | Free | HTML only; no API | Backtest and live |
| ALFRED / FRED API | Every vintage of a series as of any past date; observations carry `realtime_start`/`realtime_end` ([ALFRED](https://alfred.stlouisfed.org/), [FRED real-time docs](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html), [FRED vs ALFRED](https://fred.stlouisfed.org/docs/api/fred/fred_vs_alfred.html)) | Service since 2006; vintage depth varies per series. Example: daily 10Y TIPS yield DFII10 begins 2005-10-12 ([ALFRED DFII10](https://alfred.stlouisfed.org/series?seid=DFII10)) | Yes (this is its purpose) | Free (API key) | REST | Backtest and live. Best free PIT source for macro releases |
| BLS release schedule | Release dates by year, ICS feed; schedules to 2027 ([BLS](https://www.bls.gov/schedule/)) | Calendars from at least 2025 pages in search; older archive: unverified | Dates yes; BLS notes dates can change e.g. shutdown ([BLS Nov 2025](https://www.bls.gov/schedule/2025/11_sched.htm)) | Free | ICS / HTML | Live; historical dates better taken from FRED `release/dates` ([FRED release dates](https://fred.stlouisfed.org/docs/api/fred/release_dates.html)) |
| BEA release schedule | Not confirmed (search returned no BEA page) | unverified | unverified | Free (assumed) | unverified | Use FRED release dates instead |
| Trading Economics | Calendar, historical API | Unverified | Unknown | No free API; Basic web $29/mo; API through sales; Standard plan forbids redistribution ([pricing](https://tradingeconomics.com/analytics/pricing.aspx)) | REST | Not needed; redistribution limits conflict with a public X account |
| ForexFactory | Web calendar | Unverified | Unknown | No official API; notices say calendar schedules may not be copied or redistributed without permission ([notices](https://www.forexfactory.com/notices)) | none | Avoid: licence risk for a public bot |

## 5. Commodity drivers (GLD, SLV, energy-linked names)

| Source | What it gives | History start | PIT? | Free / cost | API | Fit |
|---|---|---|---|---|---|---|
| CFTC COT | Weekly futures positioning (gold, silver, crude, nat gas etc.). Futures-only file from 1986; combined 1995; disaggregated from Sept 2009 (per page); released Fridays 3:30pm ET for Tuesday data ([CFTC](https://cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm), [explanatory notes](https://www.cftc.gov/MarketReports/CommitmentsOfTraders/ExplanatoryNotes/index.htm)) | 1986 / 2009 as stated | Yes: "historical data is not updated once published" (search summary of CFTC). Use the Friday release date, not Tuesday, as the knowledge time | Free | Downloads + API since Oct 2022 | Backtest and live |
| EIA Open Data v2 | Weekly Petroleum Status Report, gas storage, prices; WPSR in API within two hours of release ([EIA docs](https://www.eia.gov/opendata/documentation.php)) | Series-dependent, unverified | No (v2 dropped the "updated" field per a third-party guide, [OilPriceAPI](https://www.oilpriceapi.com/eia-api)); revisions overwrite. Timestamp release dates ourselves | Free key | REST | Live; backtest with caution |
| Real rates | 10Y TIPS yield DFII10 daily from 2005-10-12; weekly WFII10 from 2003-01-03 ([ALFRED DFII10](https://alfred.stlouisfed.org/series?seid=DFII10), search results above) | 2005 daily | Yes via ALFRED (market series, rarely revised) | Free | FRED API | Backtest (from 2005) |
| NOAA Climate Data Online | GHCN-Daily station weather, degree days listed in dataset description ([NCEI CDO](https://www.ncei.noaa.gov/cdo-web/webservices/getstarted)) | Station-dependent, unverified | No (QC revisions possible; not stated) | Free token | REST | Marginal for this basket; Ceg/nat-gas demand only |
| Shipping / satellite (paid examples) | Kpler, Vortexa, MarineTraffic | Unverified | Unknown | Kpler enterprise, not published; MarineTraffic about GBP 10-100/user/mo third-party ([G2](https://g2.com/products/kpler-marinetraffic/pricing)); Vortexa/Orbital Insight pricing not found | REST (Kpler Direct Access) | Paid only; skip for now |

## 6. Positioning

| Source | What it gives | History start | PIT? | Free / cost | API | Fit |
|---|---|---|---|---|---|---|
| CFTC COT | See section 5 | 1986 | Yes | Free | Yes | Backtest |
| FINRA equity short interest | Twice-monthly short interest per US equity; published about 7th business day after settlement date ([FINRA reporting dates](https://www.finra.org/filing-reporting/short-interest/short-interest-reporting-due-dates)) | Earliest date in archive: unverified; third-party API starts Dec 2017 ([API Ninjas](https://api-ninjas.com/api/shortinterest)) | Use the publication date, not the settlement date, as knowledge time. Revisions: unknown | Free; whether an API key is needed: unverified ([FINRA API doc](https://WWW.FINRA.ORG/sites/default/files/Equity_Short_Interest_Data_File_Download_API.pdf)) | REST (`api.finra.org`) | Backtest if archive reaches 2016; live. Does not cover ETFs the same way (unverified) |
| ETF flows (GLD, SLV) | Sponsor daily disclosures of shares outstanding, NAV; flow = change in shares x NAV ([Vault Report](https://thevaultreport.com/etf-flows)) | Sponsor bulk history: unverified | Unknown | Free on sponsor sites; etf.com tables are articles with no API found ([etf.com](https://www.etf.com/node/135065.md)) | None confirmed | Live; backtest needs our own scrape archive |
| Coinalyze | Futures open interest and funding history | Depth not stated ([Coinalyze API docs](https://api.coinalyze.net/v1/doc)) | Unknown | Free, key via account, 40 calls/min; cite source | REST | Live; backtest depth unverified |
| CoinGlass | Funding, OI, liquidations | Free tier reported as real-time only, no history; paid from about $29/mo (third-party; sources conflict) ([pricing](https://coinglass.com/pricing), [ComparEdge](https://comparedge.com/tools/coinglass/pricing)) | Unknown | see left | REST | Live only on free tier |

Better free crypto funding history: exchange public endpoints (Hyperliquid, Binance, Deribit). Not researched in this pass; unverified.

## 7. What quant research uses: "when X happens, Y follows"

| Effect | Evidence and reported size | Status / caveat | Link |
|---|---|---|---|
| Pre-FOMC announcement drift (Lucca-Moench, J. Finance 2015) | S&P 500 rose on average 49 bps in the 24 hours before FOMC announcements since 1994 | Later work reports it faded after the original sample (Kurov-Wolfe-Gilbert "Disappearing" drift); Lucca-Moench note the post-2011 period remains puzzling | [NBER paper](https://conference.nber.org/conf_papers/f66717.pdf), [Liberty Street 2018](https://libertystreeteconomics.newyorkfed.org/2018/11/the-pre-fomc-announcement-drift-more-recent-evidence.html), [Kurov et al.](https://www.skidmore.edu/economics/documents/KurovWolfeGilbert-TheDisappearingPre-FOMC-Announce-Drift-200914.pdf) |
| Variance risk premium predicts market returns (Bollerslev-Tauchen-Zhou, RFS 2009) | Working paper: VRP explains over 15% of quarterly excess market return variation, 1990-2005; with P/E over 25% (FEDS version). Published abstract gives no single R^2 in what I retrieved | In-sample, quarterly, uses high-frequency realised variance and model-free implied variance | [FEDS 2007](https://www.federalreserve.gov/pubs/feds/2007/200711/index.html), [SSRN](https://papers.ssrn.com/abstract=948309) |
| Geopolitical risk and gold (Caldara-Iacoviello, AER 2022 and later work) | GPR index peaks coincide with elevated geopolitical stress; Vontobel finds gold "often begins to rally post-event"; ECB calls gold a safe haven in stress | BIS working paper 1380 reports the link weakened 2024-2026 and is nonlinear, conditional on financial conditions. I did not verify the AER paper's own results | [BIS WP 1380](https://www.bis.org/publications/working-paper-1380-chasing-el-dorado-gold-under-shifting-geopolitical-and-financial-condition), [ECB FSR box](https://www.ecb.europa.eu/press/financial-stability-publications/fsr/focus/2025/html/ecb.fsrbox202505_02~7f616fcd3f.da.html), [AER](https://www.aeaweb.org/doi/10.1257/aer.20191823) |
| Commodity hedging pressure (COT) | Theory: futures premium set by producer/consumer hedging imbalance; evidence "less compelling" in longer samples (Rouwenhorst-Tang 2012); stronger when volatility is high (Basu-Miffre 2013); strong negative relation including longer-dated futures (RBA) | I did not retrieve the original de Roon-Nijman-Veld paper, so no effect size is quoted | [RBA RDP 2017-03](https://www.rba.gov.au/publications/rdp/2017/2017-03/related-literature-and-theory.html) |
| News tone (GDELT GKG) and returns | Studies on FTSE 100, Chinese equities and FX/bond report tone has predictive power or tradable returns | Academic papers and a thesis, not replications; no effect size taken; out-of-sample robustness unchecked | [Fin. Res. Lett.](https://doi.org/10.1016/j.frl.2021.101943), [arXiv 2009.14281](https://arxiv.org/pdf/2009.14281.pdf), [arXiv 2505.16136](https://arxiv.org/pdf/2505.16136v1) |

Project rule reminder: none of these count as edge here; each becomes a trial in `prereg/TRIAL_LOG.md` and passes the DSR >= 0.95 gate before any "this works" claim.

---

## Recommended free stack

| Input | Source | History start | PIT status |
|---|---|---|---|
| FOMC dates | Federal Reserve calendars (+ historical page) | 2021 on main page; older on linked page, unverified | Yes (published schedule) |
| Macro release timing and vintages | FRED/ALFRED API | Series-dependent (since 2006 service) | Yes |
| Real rates | DFII10 via ALFRED | 2005-10-12 | Yes |
| Release calendars | FRED release dates (BLS ICS for live) | Series-dependent | Dates yes |
| Geopolitical risk | Caldara-Iacoviello GPR | 1985 | No: archive our own monthly download vintage and apply publication lag |
| Policy uncertainty | EPU daily via FRED/ALFRED | 1985 | Likely via ALFRED, unverified |
| News tone/events | GDELT 2.0 GKG/Events | 2015-02-19 | Mostly; source-coverage drift |
| Gold/silver/energy positioning | CFTC COT (disaggregated) | 1986 legacy / 2009 disaggregated | Yes; use Friday release time |
| Short interest | FINRA (twice monthly) | Archive start unverified | Use publication date |
| Market-wide put/call | Cboe free page + daily stats | 2006-11-01 | Likely yes |
| Per-name equity options (cheap, not free) | ORATS backfill | 2007-01-01 | Snapshots, unknown label |
| Crypto vol | Deribit DVOL (public API) | Unverified; Tardis shows 2021 for stream | Unknown |
| Crypto funding/OI | Coinalyze free API (collect forward) | Unverified | Unknown |
| ETF flows GLD/SLV | Sponsor daily disclosures, own scrape | Forward-only unless bulk history found | Own timestamps |
| Energy fundamentals | EIA v2 | Series-dependent | No; timestamp at ingest |
| Live option snapshots | Yahoo (collect daily from now) | Forward-only | Own timestamps |

## Three biggest gaps where only paid data works

1. Point-in-time per-name option history (IV, skew, OI by strike) for 2016 and earlier: OptionMetrics IvyDB (1996+, WRDS/institutional) or Cboe DataShop; ORATS is the cheap proxy from 2007 but still paid. No free source found.
2. Point-in-time entity-level news/event scoring: RavenPack (2000+, PIT claimed) or Dow Jones archives. GDELT is free but starts 2015 and drifts in source coverage; NewsAPI free tier has only about a month.
3. Crypto options and derivatives history with strike-level detail: Tardis.dev/Amberdata/Laevitas are paid, and all start no earlier than about 2018-2019, so a 2016 start is impossible for crypto.

Not verified in this pass: Deribit DVOL start date, FINRA short-interest archive start, BEA calendar, Coinalyze history depth, Tardis price tiers, FOMC pre-2021 dates, full Massive options history by tier.
