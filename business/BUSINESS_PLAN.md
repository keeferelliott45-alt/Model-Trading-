# BUSINESS_PLAN.md — OUTLINE v1 (awaiting owner approval; draft in T6.2, final in T6.5)

Rule for every section: each claim cites the report (§ number) or an external source with URL and access date. Assumptions are marked **[ASSUMPTION]**. No figure is presented as expected income without low/base/high cases.

## 1. Positioning — "the honest quant account"
- What it is: a clearly automated, labelled research bot that publishes model state, signals and a complete, timestamped track record, losses included (report §5 "Making the bot credible").
- Why that is the moat: screenshot-P&L signal accounts can't prove anything; ours has hashed, pre-committed signals in a public repo, weekly scorecards and monthly failure threads (report §5 items 1–5). Role models named in the report: Quantpedia, Robot Wealth, Corey Hoffstein / Newfound Research, Numerai-style public leaderboards.
- What we will never be: a paid-signal or "buy now" account (report §5 financial-promotion rules).

## 2. Audience growth plan
- Content pillars: daily model state · weekly scorecard · monthly "what didn't work" thread · methodology threads (validation, Kaggle lessons, regime model explained).
- Cadence: e.g. 1–3 posts/day without links (≈$0.45–1.35/month API; report §5).
- Growth targets by month 1–12 **[ASSUMPTION, to be set from comparable accounts]** with metrics: followers, verified followers, impressions, engagement rate, profile→repo clicks, newsletter sign-ups.
- 30-day silent period before going public (report §5).

## 3. Revenue paths, ranked by risk and effort
| Path | Risk | Effort | Notes / what must be verified |
|---|---|---|---|
| X creator payouts | Low reg. risk, low reliability | Low | Report: Creator Revenue Sharing (5M impressions/3 months, 500 verified followers) reportedly replaced 2026-09-07 by "Original Content Rewards" (Premium, 500 verified followers, 500k verified Home impressions/90 days) — secondary sources only. **Verify on X help pages (T6.3).** Monetizing may add conflict-of-interest disclosure duties (report §5). |
| Sponsorships from tools/data vendors (not coins/tokens) | Low–medium | Medium | Must be disclosed in each post; no coin or exchange-referral sponsorships. |
| Paid research newsletter / methodology content (general, non-personalized) | Medium | Medium | Education and methodology, not signals; framing rules still apply. |
| Open-source repo + portfolio value (internships, consulting) | Low | Low–medium | Probably the most reliable near-term value. |
| Paid signals | **Highest** | — | Flagged: requires a securities lawyer before any step (report §5; ESMA/BaFin/CSA). Out of scope until then. |

## 4. Compliance (not legal advice; T6.4 fills each with quoted sources)
- **EU — ESMA / MAR:** ESMA Jan 2026 finfluencer factsheet: sharing an opinion on whether a crypto/share will go up or down can be an investment recommendation; "disclaimers ... will not protect you"; objective presentation, conflicts disclosed per channel; personalized buy/sell/hold = investment advice needing a licence (report §5).
- **Germany — BaFin** (owner's residence): "Five Points to Note for Influencers" (19 Aug 2026): personalized recommendations need prior authorization; avoid "buy now", return promises, promoting illiquid assets you hold (report §5).
- **Canada — CSA / CIRO** (owner's citizenship): Joint Staff Notice 31-369 (11 Dec 2025): certain emojis/phrases can amount to a recommendation; disclosures needing extra clicks are insufficient; promotion can trigger registration/disclosure rules (report §5). Applicability to a non-resident citizen to be confirmed **[ASSUMPTION]**.
- **X platform rules:** "Automated" label linked to a human account, bio discloses operator, no unsolicited automated replies/mentions, no impersonating humans, reads only via official API (report §5).
- Practical rules list = the T5.3 linter rules.

## 5. Cost model and break-even
- X API pay-per-use: $0.015/post, $0.20 with URL, $0.005/post read, cap 3M reads/cycle (report §5). Posting 3/day ≈ $1.35/month; sentiment reads ≈ $20–50/month (report §5). Budget alert $25/month.
- Data: free sources today (Bitget, Hyperliquid, CoinMetrics community, FRED, yfinance); optional paid OI/on-chain later.
- Compute: current cloud sessions; LLM classification cost per day **[ASSUMPTION, measured in T5.5]**.
- X Premium if pursuing creator payouts.
- Break-even table: monthly costs vs low/base/high revenue.

## 6. Kill / pivot criteria for the business
- Model fails T3.6 (DSR < 0.95 or PBO > 0.4) → no signal content; pivot to a methodology/education account or stop.
- Paper-track kill rule fires → public post-mortem; continue only as research content.
- Audience thresholds **[ASSUMPTION, set in T6.2]**: e.g. under X followers and Y impressions by month 6 → change format or stop.
- Any compliance doubt → pause posting, get advice.

## 7. Milestones
- 6 months **[ASSUMPTION]**: harness + layers validated or rejected; 90-day paper track complete; bot public ≥ 60 days; first monthly failure threads; first verified-follower count.
- 12 months **[ASSUMPTION]**: decision on monetization path; repo as public portfolio; revenue cases updated with real data.

## 8. Revenue scenarios (filled in T6.5 with 30 days of bot data)
| Case | Followers @12m | Monthly revenue | Source of assumption |
|---|---|---|---|
| Low | — | — | — |
| Base | — | — | — |
| High | — | — | — |
