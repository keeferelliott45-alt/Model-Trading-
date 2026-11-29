"""Synthetic acceptance of the validation harness (T2.8). Not a strategy trial; nothing is appended to TRIAL_LOG.

Ambiguity note: the planted signal s is an AR(1) (phi=0.9) with unit marginal variance, so that the +1 bar delay stress
(rule 5) still sees the edge; next-period return = coef * s + N(0, 0.02).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from validation.costs import CostModel  # noqa: E402
from validation.cpcv import cpcv_splits  # noqa: E402
from validation.report_card import report_card, to_markdown  # noqa: E402
from validation.stress import run_book, stress_nets  # noqa: E402

PHI = 0.9


def _signal(rng, T, N):
    s = np.empty((T, N))
    s[0] = rng.normal(size=N)
    e = rng.normal(size=(T, N)) * np.sqrt(1 - PHI**2)
    for t in range(1, T):
        s[t] = PHI * s[t - 1] + e[t]
    return s


def _book(s, index, cols, k=5, w=0.1):
    rk = s.argsort(axis=1).argsort(axis=1)
    N = s.shape[1]
    W = np.where(rk >= N - k, w, np.where(rk < k, -w, 0.0))
    return pd.DataFrame(W, index=index, columns=cols)


def run_acceptance(n_days=2000, n_assets=20, seed=7, n_boot=10_000):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2019-01-01", periods=n_days, freq="D")
    cols = [f"A{i}" for i in range(n_assets)]
    cm = CostModel({c: "hyperliquid" for c in cols})
    kw = dict(cost_model=cm, sigma_daily=0.02, adv_usd=1e9)
    splits = cpcv_splits(idx, pd.Timedelta(days=1))
    out = {}
    for case, coef in (("planted_edge", 0.003), ("noise", 0.0)):
        s = _signal(rng, n_days, n_assets)
        shocks = rng.normal(0, 0.02, (n_days, n_assets))
        R = shocks.copy()
        R[1:] += coef * s[:-1]
        R = pd.DataFrame(R, index=idx, columns=cols)
        W = _book(s, idx, cols)
        net = run_book(W, R, **kw)["net"]
        cfg = {"true": net}
        for j in range(9):
            cfg[f"noise{j}"] = run_book(_book(_signal(rng, n_days, n_assets), idx, cols), R, **kw)["net"]
        if case == "noise":  # noise case: 10 noise books
            cfg["true"] = run_book(_book(_signal(rng, n_days, n_assets), idx, cols), R, **kw)["net"]
        btc = R.mean(axis=1)
        bench = {"btc": btc, "60_40": 0.6 * btc + 0.4 * pd.Series(rng.normal(0, 0.01, n_days), index=idx)}
        nets = stress_nets(W, R, **kw)
        n_trials = 1 if case == "planted_edge" else 1199
        card = report_card(net, pd.DataFrame(cfg), splits, idx, bench, n_trials, 365,
                           {k: nets[k] for k in ("costs_x2", "delay_plus_1")}, n_boot=n_boot, seed=seed)
        out[case] = card
    return out


def verdicts(res):
    e, n = res["planted_edge"], res["noise"]
    edge_ok = (all(e["rules"][f"rule{i}"] for i in range(1, 6)) and all(v["p_consistent"] < 0.05 for v in e["spa"].values())
               and e["dsr"]["dsr"] >= 0.95)
    noise_ok = (n["dsr"]["dsr"] < 0.95 and 0.3 <= n["pbo"]["pbo"] <= 0.7
                and all(v["p_consistent"] > 0.1 for v in n["spa"].values()))
    return edge_ok, noise_ok


def main():
    res = run_acceptance()
    edge_ok, noise_ok = verdicts(res)
    md = ["# Harness acceptance (synthetic, seed 7, 2,000 days x 20 assets)", "",
          "Synthetic data only; not a strategy trial (nothing appended to TRIAL_LOG).", "",
          f"**Planted edge: {'PASS' if edge_ok else 'FAIL'}** (rules 1-5 True, SPA p_consistent < 0.05 vs both benchmarks, DSR >= 0.95 at N=1)", "",
          to_markdown(res["planted_edge"], "Planted edge (N=1)"),
          f"**Pure noise: {'REJECT' if noise_ok else 'FAIL (not rejected as required)'}** (DSR < 0.95 at N=1,199, PBO in [0.3,0.7], SPA p_consistent > 0.1)", "",
          to_markdown(res["noise"], "Pure noise (N=1,199)")]
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "harness_acceptance.md").write_text("\n".join(md))
    print("\n".join(md))
    return 0 if (edge_ok and noise_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
