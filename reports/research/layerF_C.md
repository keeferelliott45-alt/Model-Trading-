# Layer F research, domain C: does event/news information predict returns out of sample?

Research only. No code, no backtest, no TRIAL_LOG row. Searched 2026-12-02. Figures below come from search snippets and abstracts, not full-text reads, except where noted. Items marked [unverified] need a full-paper check before anything is cited in a post or doc. No component has passed validation (D-037).

## 1. Findings

- **Pre-FOMC drift (Lucca-Moench).** About 49 bps S&P 500 return in the 24h before FOMC announcements, Sept 1994-Mar 2011 (JF 2015). https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr512.html
  - Post-publication, it decays and becomes conditional. Kurov-Wolfe-Gilbert (Finance Research Letters 2021, data to Dec 2019) find it essentially gone after 2015, with and without press conferences. https://ideas.repec.org/a/eee/finlet/v40y2021ics1544612320315956.html
  - NY Fed update: Apr 2011-Jun 2018 shows about 40 bps only at meetings with a press conference and nothing significant at meetings without one. https://libertystreeteconomics.newyorkfed.org/2018/11/the-pre-fomc-announcement-drift-more-recent-evidence.html
  - Vissing-Jorgensen says the Lucca-Moench result is absent in post-publication data. https://acfr.aut.ac.nz/__data/assets/pdf_file/0012/222024/Keynote-2-vissingjorgensen.pdf
  - Cost and sample-size problem: about 8 meetings a year gives about 8 calls a year. Equity only, so no basket asset tracks it directly (BTC/ETH have no such drift documented). **Strength: weak and decayed.**
- **Announcement-day premium (Savor-Wilson).** 11.4 bps per day on CPI/employment/FOMC days versus 1.1 bps on other days, 1958-2009 (JFQA 2013); Sharpe about 10x higher on those days. https://repository.upenn.edu/fnce_papers/417
  - It is a risk premium for holding equity beta through scheduled days, not a timing alpha. Out-of-sample persistence after 2009 was not verified here.
  - Hu-Pan-Wang-Zhu find smaller pre-announcement returns around other macro releases. https://www.mit.edu/~zhuh/HuPanWangZhu_preannouncement.pdf
  - Roughly 3 to 4 event days a month; a 10 bps gross edge per day is only 2x the 5 bps per-fill cost in D-012 (about 10 bps round trip for non-Hyperliquid assets), before slippage. **Strength: moderate in-sample, equity beta only, and thin after cost.**
- **GPR and returns (Caldara-Iacoviello).** The index is a contemporaneous risk measure (AER 2022). https://www.aeaweb.org/doi/10.1257/aer.20191823
  - Gold: BIS WP 1380 (1990-2026) reports that a rise in the event-based component lifts gold returns about 0.60% at a four-month horizon, stronger when financial conditions are loose. That is an impulse response, not a tradable out-of-sample test. https://www.bis.org/publications/working-paper-1380-chasing-el-dorado-gold-under-shifting-geopolitical-and-financial-condition.pdf
  - A 1915-2021 monthly study runs an out-of-sample gold forecast exercise; I did not retrieve its R2 or Clark-West results. [unverified] https://savearchive.zbw.eu/bitstream/11159/7075/1/1785320882_0.zp214011.pdf
  - The index is not point-in-time clean (the articles-based series is revised). It is already in the repo, and v3 H10/H12 found no validated edge from it. **Strength: weak for daily/weekly trading.**
- **News-sentiment alpha (Tetlock, RavenPack).** The RavenPack long-short result is a Fama-French 3-factor alpha of about 0.74% per month, 2000-2016, with no cost or turnover estimates. https://alphaarchitect.com/the-momentum-of-news/
  - Tetlock (2007) frames sentiment moves as reversing and information moves as persisting (cited in Heston-Sinha). https://par.nsf.gov/servlets/purl/10289824
  - A 2026 working paper finds short-term reversal after very negative news days (+0.17% next day for the worst quintile), with costs unaddressed. https://agentic-sciences.github.io/assets/papers/ravenpack_sentiment_returns.pdf
  - All of this is single-stock equity with a broad cross-section. A 9-asset basket cannot reproduce it. Direct evidence on publication decay of news analytics: not found. **Strength: moderate gross in large cross-sections, weak and unproven for 9 assets.**
- **Geopolitical shocks and oil/gold.** ECB: oil price pressure from geopolitical shocks is short-lived (insignificant after about one quarter). Reactions are much milder when global oil supply is not affected. There is no clear historical relationship between geopolitical events and oil prices in general. https://www.ecb.europa.eu/pub/economic-bulletin/focus/2024/html/ecb.ebbox202308_02~ed883ebf56.en.html
  - Gold event studies are mixed; metals often show insignificant abnormal returns. https://pmc.ncbi.nlm.nih.gov/articles/PMC10641179
  - The basket has no oil asset. **Strength: weak, fades within weeks, and episodes are too few to fit.**
- **Crypto events.**
  - Halving: Asness (AQR) finds t about +0.35 for 60-day windows around halvings, blog level. https://www.dlnews.com/articles/markets/wall-street-quant-cliff-asness-analyses-bitcoin-halving/ A synthetic-control paper finds a positive 2024 effect but no robust 2020 effect. https://arxiv.org/abs/2511.05512v1 Veloso et al. (JRFM 2025) find abnormal returns shrinking as the market matures. https://www.mdpi.com/1911-8074/18/5/242 With only 4 halvings, nothing can be validated. **None.**
  - Token unlocks: industry studies only (Keyrock, 16,000 events, about 90% followed by declines; The Tie). No peer-reviewed event study found, and these are vendor reports with unknown methods. https://crypto.news/token-unlocks-almost-always-negative-for-price-keyrocks-study-reveals/ BTC and ETH have no unlock schedule. **Not applicable to basket.**
  - ETF approval: no usable search result. Single event. **None.**
- **PEAD decay.** Martineau: drift gone from non-microcap stocks by about 2006, with a decline from 2001 (Critical Finance Review 2021). https://cfr.ivo-welch.info/published/papers/martineau2021rest.pdf
  - Two 2025 papers dispute this (research-design differences), and a June 2026 paper finds diminished but non-zero drift. https://anderson-review.ucla.edu/is-post-earnings-announcement-drift-a-thing-again
  - Basket relevance: AMD, AVGO, CEG, CRWV, IREN only. CRWV and IREN are small and recent, with hard-to-borrow shorts (CRWV 3%/yr, D-014). At 4 earnings a year per name, that is about 20 calls a year. **Strength: weak; contested for large caps.**
- **LLM on headlines (Lopez-Lira and Tang).** Positive correlation between ChatGPT scores and next-day returns, stronger in small stocks and on bad news. v6 (Oct 2025) says returns decline as LLM adoption rises. https://arxiv.org/abs/2304.07619
  - Look-ahead/distraction: Glasserman-Lin anonymize headlines. In-sample, anonymized headlines do better, so distraction outweighs look-ahead. Out of sample, look-ahead is not a concern. https://arxiv.org/abs/2309.17322
  - Independent replication with costs and post-cutoff data: not found. Their headline "90% hit rate" is for a non-tradable initial reaction. **Strength: weak (gross, small-cap equity, decaying, no independent replication found).**

## 2. Evidence table

| source/method | cost | history | point-in-time? | latency | in repo? | realistic signal value |
|---|---|---|---|---|---|---|
| Pre-FOMC drift | free (FOMC dates) | 1994-2018 | yes (calendar) | known ahead | FOMC dates yes | weak: decayed after 2015, equity-only, 8 calls/yr |
| Announcement-day premium | free | 1958-2009 | yes | known ahead | CPI/NFP/FOMC flags yes | weak after cost: risk premium, not alpha |
| GPR levels/changes | free | 1900- | no (revisions) | daily/monthly | yes (GPR daily) | weak: v3 found nothing validated; gold fade |
| News sentiment (RavenPack-type) | high (vendor) | 2000- | yes (vendor) | seconds | no | weak for 9 assets: needs wide cross-section |
| Geopolitical oil/gold event | free | episodic | mostly | hours | partly (GPR) | none/weak: fades in weeks, no oil in basket |
| Crypto halving/ETF/unlock | free | 4 halvings, 1 ETF | yes | known ahead | no | none: n too small; unlocks N/A to BTC/ETH |
| PEAD (5 names) | free-low (earnings dates + EPS) | 2000s- | needs PIT consensus | days | no | weak: decayed, 20 calls/yr, shorts costly |
| LLM headline scoring | low-med (API) | 2021- (cutoff issue) | leakage risk pre-cutoff | minutes | no | weak: look-ahead pre-cutoff, post-cutoff history short |

## 3. Three most testable candidate features (daily/weekly, 9 assets)

All three are overlays or filters on existing layers, not new alpha layers. Each needs a prereg line, and every config counts toward N.

1. **Scheduled-event exposure flag.** Definition: E_t = 1 if t+1 close falls within 24h before a FOMC announcement (press-conference meetings only), else 0. Test: the return of the equal-weight basket over those windows versus other days, 2016-2026, as a size-up of 1 bar. Data: FOMC dates already in `macro_v3.py`. About 8 per year, about 80 events over the evaluation window. Purely calendar, no leakage risk. Differs from v3: v3 used FOMC/CPI/NFP as flags inside a continuous score, not as a standalone test of the drift.
2. **Post-negative-news reversal on BTC/ETH.** Definition: the daily return of BTC or ETH is at or below its trailing 252d 5th percentile (known at close t) and the 1-day lagged volume z-score is above 1. Position: long at the close of t+1, hold 3 days. Data: existing price/volume store. It uses price only as the news proxy, so there is no vendor dependency. The cost is the nearest to the D-012 Hyperliquid 9.5 bps per fill. The RavenPack reversal evidence is equity-only, so this is a transfer, not a replication.
3. **Earnings-gap continuation for AMD/AVGO/CEG/CRWV/IREN.** Definition: on the first close after an announcement, the signed gap-and-day return (close t over close t-1) scaled by trailing 60d daily sigma; take the sign if |z| is above 1.5, hold 5 days. About 20 calls a year. Data: earnings dates (point-in-time needed; domain B has the sources). It tests PEAD in the cheapest form, with no consensus data required. Expect it to fail given the decay evidence, and the result is worth stating either way.

## 4. Honest verdict

- The out-of-sample, after-cost evidence for tradable event alpha is weak: the best documented effect (pre-FOMC) has largely disappeared after 2015, PEAD is contested, and news sentiment alpha lives in broad single-stock cross-sections that a 9-asset basket cannot provide.
- Most surviving evidence is risk-premium or in-sample, with sources that do not report costs; none gives a net Sharpe for this basket. Treat Layer F as a conditional context overlay to be tested, not a signal layer.
- Event counts are too low for validation at N = 1,244: a power sketch (about 1% per-call sd, 0.1% mean) needs about 600 calls for ordinary significance and about 2,000+ at the DSR hurdle. At 8 to 20 calls a year, that is decades, so expect no candidate to reach DSR 0.95.
