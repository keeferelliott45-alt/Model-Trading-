# Layer F research, domain D: confluence-gate structure and validation

Research only. No code, no backtest, no TRIAL_LOG row. Numbers marked (calc) were computed here from standard formulas; repo figures come from `reports/v3_h12.md`. Web search returned mostly secondary summaries, so primary-paper details marked (unverified) should be checked in the book/paper before being relied on.

## 1. Findings

- **Meta-labelling is the sanctioned form of "gate".** A primary model fixes the side; a secondary binary classifier decides act/skip and can map its probability to size, e.g. (p-0.5)/0.5 clipped to [0,1] (Advances in Financial ML, ch. 3). It is meant to raise precision without losing recall. https://en.wikipedia.org/wiki/Meta-Labeling , https://www.mql5.com/en/articles/22274
- **Meta-labelling is no free lunch.** Sizing/filtering correctly is as hard as signal generation; it adds a second model to overfit. https://www.quantconnect.com/forum/discussion/14706/why-meta-labeling-is-not-a-silver-bullet/
- **AND-gate vs composite.** Fisher-Shah-Titman (2014) found that a joint, integrated value+momentum signal beat blending two separately formed portfolios. The conditional variant ("trade value only if momentum > X") has a threshold X, which is an extra free parameter. Asness-Moskowitz-Pedersen (2013) use a simple 50/50 blend with no threshold. https://alphaarchitect.com/2014/09/mixing-momentum-and-value-a-winning-combination/ , https://pages.stern.nyu.edu/~lpederse/papers/ValMomEverywhere.pdf . Takeaway: no source shows a hard AND-gate beating a smooth composite; gates trade away sample size for a threshold.
- **Multiple-testing hurdle.** Harvey-Liu-Zhu (2016) argue a new factor needs t > 3.0 after data mining across hundreds of tests. https://nber.org/papers/w20592
- **DSR trial counting.** The DSR benchmark SR0 grows with N through Phi^-1(1-1/N) and Phi^-1(1-1/(Ne)) and with the variance of trial Sharpes. Correlated trials overstate N; ONC / hierarchical clustering / eigenvalue methods estimate an effective N, and clustering gives a lower bound. https://en.wikipedia.org/wiki/Deflated_Sharpe_ratio . One paper cut 2,304 trials to 9 clusters (https://arxiv.org/pdf/1910.05555). Repo rule D-014 forbids reducing N, so the effective-N figure may be reported as a sensitivity only, not used for the gate.
- **Overlapping events and CPCV.** Clustered events share return paths; average uniqueness = mean over an event's life of 1/(concurrent events), and below about 0.5 means heavy overlap. Sequential bootstrap and purge+embargo address this (AFML ch. 4, 7, 12). https://www.mql5.com/en/articles/23137 , https://open-quant.github.io/openquant/modules/sampling , https://en.wikipedia.org/wiki/Purged_cross-validation
- **Repo evidence on gates (H12).** The strict gate (macro must agree with quant): median split Sharpe 0.289, DSR 0.013, vs ungated H11 raw 1.074. Soft gate (only veto when macro opposes): 1.197, DSR 0.673 (N=1244), still FAIL. The soft gate adds roughly +0.12 Sharpe over ungated, which is inside noise at this sample. Strict gate lost the macro book's own information (H10 rules alone 0.367). The extra degrees of freedom were: strict/soft choice, the stop (2 sigma_20d sqrt5), the re-entry rule, and the in-split config selection.

### Power calculation (calc)
Test: one-sided mean call P&L > 0, normal approximation, power 0.80. Required independent calls n = ((z_alpha + 0.84) / SR_call)^2, where SR_call = mean / SD per call.

| SR per call | alpha 0.05 | alpha 0.00135 (t about 3) |
|---|---|---|
| 0.10 (your example: +0.1% mean, symmetric +-1% payoffs, hit 55%) | 618 | 1,476 |
| 0.20 | 155 | 369 |
| 0.34 (repo soft gate, derived) | 53 | 128 |

- The 55%-hit example: mean 0.1% with 55% hits implies win/loss size about 1%, so SD about 1% and SR_call 0.10. The hit-rate test alone (55% vs 50%) needs 616 calls at 5%, 1,473 at t about 3.
- DSR bar: at N=1,244 the expected maximum of N null z-scores is about 3.32 sigma (calc, Bailey/LdP formula). So the practical bar is about t 3.3 plus power margin, i.e. n about 1,500+ for SR_call 0.10, or about 135 calls for SR_call 0.34.
- Repo soft gate per call, backed out from H12 (hit 0.445, payoff ratio 2.65, mean 5.4 bps): loss about 8.7 bps, win about 22.9 bps, SD about 15.7 bps, SR_call about 0.34. 78.6 calls/yr, about 790 pooled over 10 years.
- Calls are not independent: 9 assets with correlated risk-on/off exposure, weekly holds, overlapping stops. If average uniqueness is about 0.3 to 0.5 (assumption, must be measured), effective n is about 240 to 400, not 790. A real catalyst layer with a few rare events per year gives 5 to 20 calls/yr, so about 50 to 200 calls in 10 years: detectable only if SR_call is at least 0.2 to 0.4 at alpha 0.05, and not at DSR-grade confidence unless SR_call is at least about 0.45 (calc: MDE at n=200, t=3.84 is 0.27 per call; at n=80 it is 0.43).

## 2. Methods table

| method | cost | history | point-in-time? | latency | in repo? | realistic signal value |
|---|---|---|---|---|---|---|
| Hard AND-gate (strict) | free | n/a | yes | daily | yes, H12 strict | None: DSR 0.013, kills the quant book's calls (104/yr, hit 49.5%, 0.7 bps/call) |
| Soft veto gate | free | n/a | yes | daily | yes, H12 soft | Weak: +0.12 Sharpe vs ungated, DSR 0.673, 2 configs only; not distinguishable from noise |
| Weighted sum / composite score | free | n/a | yes | daily | partly (H10 logit) | Weak-moderate: fewest thresholds; AMP/FST evidence is for factors, not events |
| Regime-conditional sizing (continuous, vol-style scaling of an existing book) | free | n/a | yes | daily | partly (c x 10% vol book) | Weak-moderate: one smooth parameter; cannot create alpha, can reduce drawdown |
| Meta-labelling (secondary classifier on primary calls) | free | needs many calls | yes if features PIT | daily | no | Weak here: needs hundreds of labelled calls; adds a model to overfit |
| Effective-N via ONC/clustering | free | n/a | n/a | n/a | no (D-014 forbids lowering N) | Diagnostic only |

## 3. Three most testable candidate features (9-asset basket, daily/weekly)

1. **Event-window size cap (sizing, not direction).** On a known-event day set (FOMC, CPI, NFP dates already in `connectors/macro_v3.py`), multiply every existing book weight by s in {1, 0.5} (single pre-registered value 0.5) from close t-1 to close t. Direction untouched; it tests whether the book's per-day Sharpe or tail on event days differs from non-event days. Source: macro_v3 event dates. One config. Differs from H12: no threshold on a macro score, no entry/exit logic, no stop.
2. **Continuous macro-tilt multiplier with no threshold.** w_t = quant_weight x clip(1 - 0.5 x z_c, 0.5, 1.0) where z_c is the existing H10 context score z-scored on a trailing 252-day window, only ever shrinking (never reversing or adding). Source: H10 context score. Differs from the soft gate: the soft gate is a binary veto at a sign; this is a smooth shrink with the single shrink constant fixed before data.
3. **Meta-label calibration check on the existing soft-gate calls (descriptive, no new strategy).** For the ~790 pooled H12 soft calls, regress call P&L on one pre-registered covariate (macro score at entry) and report the t-stat, effective n (via average uniqueness), and a block-bootstrap CI clustered by week. Source: `reports/v3_h12_calls.csv`. Adds at most one trial and tells us whether any gate information exists before building more.

Each feature has one free parameter, counted as +1 trial each (N 1,244 -> 1,247) at minimum; every variant tried must be appended.

## 4. Validation recipe for an overlay with clustered events (recommendation)
- Count every gate variant (threshold, stop, re-entry, selection rule) as a trial; never reduce N. Report an effective-N clustered DSR only as a labelled sensitivity.
- Pre-register one threshold-free form (items 1 or 2). Do not tune thresholds on OOS; the repo's H12 already shows how selection-in-split plus stop plus re-entry multiplies freedom.
- CPCV: purge by event window plus holding period, embargo at least the hold; weight or bootstrap calls by average uniqueness; report effective n next to raw n; bootstrap by event-cluster (week) blocks.
- Pass rule for any event overlay: effective n >= 150 AND the incremental delta-Sharpe CI over the ungated book excludes 0 AND DSR >= 0.95. If effective n < 150, report "untestable at this sample" rather than a verdict.

## 5. Honest verdict
- The repo's DSR is already binding at N=1,244; a rare-event layer yields 50 to 200 calls, which only detects per-call Sharpe of at least 0.27 to 0.43 (about 4x what the literature shows for event anomalies), so a DSR-grade pass is essentially unreachable.
- Hard AND-gates are the worst structure (H12 strict DSR 0.013); if anything is kept, use a smooth, threshold-free, shrink-only multiplier, and treat the soft gate's +0.12 Sharpe as unproven.
- Best use of Layer F is as a descriptive overlay/risk-flag with the effective-n caveat stated, not as a signal claimed to work.
