"""Layer A models (D-034): Gaussian HMM (2 or 3 states) with FILTERED forward-only probabilities, and L2 logistic.

The HMM is fitted with hmmlearn on the training rows of one CPCV split (contiguous runs passed via `lengths`), and p_t is then
computed with our own forward recursion over the whole timeline using the fitted startprob/transmat/emission parameters.
predict_proba / score_samples (forward-backward, i.e. smoothed) are never used."""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from scipy.special import logsumexp
from scipy.stats import multivariate_normal
from sklearn.linear_model import LogisticRegression

CONFIGS = {"hmm2": 2, "hmm3": 3, "logit": None, "logit_prereg": None}


def standardizer(X: np.ndarray, train_idx: np.ndarray):
    mu = np.nanmean(X[train_idx], axis=0)
    sd = np.nanstd(X[train_idx], axis=0, ddof=1)
    sd = np.where(sd > 0, sd, 1.0)
    return lambda Z: (Z - mu) / sd


def _runs(idx: np.ndarray):
    """Split sorted integer positions into contiguous runs -> (positions, lengths)."""
    idx = np.sort(idx)
    br = np.where(np.diff(idx) > 1)[0] + 1
    parts = np.split(idx, br)
    return idx, [len(p) for p in parts]


def log_emissions(model, X: np.ndarray) -> np.ndarray:
    K = model.n_components
    out = np.empty((len(X), K))
    for k in range(K):
        out[:, k] = multivariate_normal(mean=model.means_[k], cov=model.covars_[k], allow_singular=True).logpdf(X)
    return out


def forward_filter(startprob: np.ndarray, transmat: np.ndarray, log_b: np.ndarray) -> np.ndarray:
    """alpha_t(k) = P(state_t = k | x_1..x_t). Strictly forward: row t depends only on log_b[:t+1]."""
    T, K = log_b.shape
    with np.errstate(divide="ignore"):
        lstart, ltrans = np.log(startprob), np.log(transmat)
    out = np.empty((T, K))
    la = lstart + log_b[0]
    la -= logsumexp(la)
    out[0] = np.exp(la)
    for t in range(1, T):
        la = logsumexp(la[:, None] + ltrans, axis=0) + log_b[t]
        la -= logsumexp(la)
        out[t] = np.exp(la)
    return out


def risk_on_state(filt: np.ndarray, next_ret: np.ndarray, train_idx: np.ndarray) -> int:
    """State with the highest mean next-day basket return, using TRAINING rows only (filtered-probability weighted)."""
    ok = train_idx[np.isfinite(next_ret[train_idx])]
    w = filt[ok]
    m = (w * next_ret[ok, None]).sum(axis=0) / np.maximum(w.sum(axis=0), 1e-12)
    return int(np.argmax(m))


def fit_hmm_p(X: np.ndarray, next_ret: np.ndarray, train_idx: np.ndarray, n_states: int, seed: int = 0) -> np.ndarray:
    """Per-row risk-on probability p_t (filtered). X: raw inputs (T x 8, no NaN). Fit on train_idx rows only."""
    from hmmlearn.hmm import GaussianHMM
    z = standardizer(X, train_idx)
    Z = z(X)
    pos, lengths = _runs(train_idx)
    m = GaussianHMM(n_components=n_states, covariance_type="full", n_iter=200, random_state=seed)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m.fit(Z[pos], lengths)
    filt = forward_filter(m.startprob_, m.transmat_, log_emissions(m, Z))
    k = risk_on_state(filt, next_ret, train_idx)
    return filt[:, k]


def fit_logit_p(X: np.ndarray, label: np.ndarray, train_idx: np.ndarray) -> np.ndarray:
    """label: 1.0/0.0, NaN where the 20-day forward return is not fully observed. L2, C=1."""
    z = standardizer(X, train_idx)
    ok = train_idx[np.isfinite(label[train_idx])]
    clf = LogisticRegression(C=1.0, max_iter=1000)  # default penalty is L2
    clf.fit(z(X[ok]), label[ok].astype(int))
    return clf.predict_proba(z(X))[:, list(clf.classes_).index(1)]


def fit_p(config: str, X, next_ret, label, train_idx, seed: int = 0) -> np.ndarray:
    if config in ("logit", "logit_prereg"):
        return fit_logit_p(X, label, train_idx)
    return fit_hmm_p(X, next_ret, train_idx, CONFIGS[config], seed)
