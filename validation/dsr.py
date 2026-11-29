"""Probabilistic / Deflated Sharpe Ratio (Bailey & Lopez de Prado). Skew/kurtosis are biased moment estimators; n_trials<=1 gives SR0=0."""
from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np
from scipy import stats

EULER_GAMMA = 0.5772156649
BASE_TRIALS = 1199


def trial_count(trial_log="prereg/TRIAL_LOG.md") -> int:
    p = Path(trial_log)
    if not p.is_absolute() and not p.exists():
        p = Path(__file__).resolve().parents[1] / trial_log
    total = BASE_TRIALS
    in_section = False
    for line in p.read_text().splitlines():
        s = line.strip()
        if s.startswith("## "):
            in_section = s.lower().startswith("## new trials")
            continue
        if not in_section or not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 5 or cells[0].lower() == "id" or set(cells[0]) <= set("-: "):
            continue
        m = re.search(r"\d[\d,]*", cells[4])
        if m:
            total += int(m.group(0).replace(",", ""))
    return max(total, BASE_TRIALS)


def _sr(r):
    r = np.asarray(r, float)
    return r.mean() / r.std(ddof=1)


def psr(returns, sr_benchmark=0.0) -> float:
    r = np.asarray(returns, float)
    r = r[~np.isnan(r)]
    T = len(r)
    sr = _sr(r)
    g3 = stats.skew(r)
    g4 = stats.kurtosis(r, fisher=False)
    denom = math.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr**2)
    return float(stats.norm.cdf((sr - sr_benchmark) * math.sqrt(T - 1) / denom))


def expected_max_sr(n_trials, var_sr) -> float:
    if n_trials <= 1:
        return 0.0
    N = float(n_trials)
    g = EULER_GAMMA
    return math.sqrt(var_sr) * ((1 - g) * stats.norm.ppf(1 - 1 / N) + g * stats.norm.ppf(1 - 1 / (N * math.e)))


def deflated_sharpe(returns, n_trials, var_sr=None, periods_per_year=365) -> dict:
    r = np.asarray(returns, float)
    r = r[~np.isnan(r)]
    T = len(r)
    if var_sr is None:
        var_sr = 1.0 / (T - 1)  # D-021 null variance of the per-period Sharpe estimator
    sr0 = expected_max_sr(n_trials, var_sr)
    sr = _sr(r)
    return {"dsr": psr(r, sr0), "sr_per_period": float(sr), "sr_annual": float(sr * math.sqrt(periods_per_year)),
            "sr0": float(sr0), "n_trials": int(n_trials), "T": int(T)}
