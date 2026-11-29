"""Report card applying prereg section 4 rules 1-5. Split Sharpe is annualised (mean/std*sqrt(ppy)); SPA p reported is p_consistent."""
from __future__ import annotations

import numpy as np
import pandas as pd

from validation.bootstrap import bootstrap_report
from validation.dsr import deflated_sharpe
from validation.pbo import pbo
from validation.spa import spa_test


def split_sharpes(net: pd.Series, splits, timestamps, periods_per_year=365) -> np.ndarray:
    x = net.reindex(pd.DatetimeIndex(timestamps)).to_numpy(float)
    out = []
    for s in splits:
        v = x[s.test_idx]
        v = v[~np.isnan(v)]
        sd = v.std(ddof=1) if len(v) > 1 else np.nan
        out.append(v.mean() / sd * np.sqrt(periods_per_year) if sd and sd > 0 else np.nan)
    return np.array(out)


def report_card(net, configs, splits, timestamps, benchmarks, n_trials, periods_per_year=365, stressed=None,
                n_boot=10_000, seed=0) -> dict:
    ss = split_sharpes(net, splits, timestamps, periods_per_year)
    med = float(np.nanmedian(ss))
    share = float(np.nanmean(ss > 0))
    p = pbo(configs)
    d = deflated_sharpe(net.dropna(), n_trials, periods_per_year=periods_per_year)
    spa = {name: spa_test(net, b, n_boot=n_boot, seed=seed) for name, b in benchmarks.items()}
    boot = bootstrap_report(net.dropna(), n_paths=n_boot, periods_per_year=periods_per_year, seed=seed)
    card = {"n_splits": len(ss), "median_split_sharpe": med, "share_splits_positive": share, "pbo": p, "dsr": d,
            "spa": spa, "bootstrap": boot, "rules": {"rule1": med > 0, "rule2": share >= 0.60, "rule3": p["pbo"] <= 0.4}}
    if stressed:
        card["stressed_median_split_sharpe"] = {}
        for key, rule in (("costs_x2", "rule4"), ("delay_plus_1", "rule5")):
            if key in stressed:
                m = float(np.nanmedian(split_sharpes(stressed[key], splits, timestamps, periods_per_year)))
                card["stressed_median_split_sharpe"][key] = m
                card["rules"][rule] = m > 0
    card["pass_all_rules"] = all(card["rules"].values())
    return card


def to_markdown(card: dict, title="Report card") -> str:
    L = [f"### {title}", "", "| item | value |", "|---|---|",
         f"| splits | {card['n_splits']} |",
         f"| median split Sharpe | {card['median_split_sharpe']:.3f} |",
         f"| share of splits Sharpe > 0 | {card['share_splits_positive']:.3f} |",
         f"| PBO ({card['pbo']['n_combinations']} combos) | {card['pbo']['pbo']:.3f} |",
         f"| DSR (N={card['dsr']['n_trials']}) | {card['dsr']['dsr']:.4f} (SR/yr {card['dsr']['sr_annual']:.2f}, SR0/period {card['dsr']['sr0']:.4f}) |"]
    for k, v in card["spa"].items():
        L.append(f"| SPA vs {k} | p_consistent {v['p_consistent']:.4f} (lower {v['p_lower']:.4f}, upper {v['p_upper']:.4f}) |")
    b = card["bootstrap"]
    L += [f"| bootstrap Sharpe p5 / median | {b['sharpe_p5']:.2f} / {b['sharpe_median']:.2f} |",
          f"| bootstrap max DD median / p95 | {b['maxdd_median']:.3f} / {b['maxdd_p95']:.3f} |",
          f"| P(losing year) | {b['p_losing_year']:.3f} |"]
    for k, v in card.get("stressed_median_split_sharpe", {}).items():
        L.append(f"| median split Sharpe, {k} | {v:.3f} |")
    L += ["", "| rule | result |", "|---|---|"] + [f"| {k} | {'PASS' if v else 'FAIL'} |" for k, v in card["rules"].items()]
    L.append(f"| all rules | {'PASS' if card['pass_all_rules'] else 'FAIL'} |")
    return "\n".join(L) + "\n"
