"""V3-H10 macro context layer (prereg v3): context c[a,t] in {-1, 0, +1} per asset from daily macro inputs, each lagged to its knowledge date.

Inputs (connectors/macro_v3.macro_inputs): vix_z, epu_z, gpr_z (252-day z), dfii_chg20 (DFII10 20-day change, pp), dxy_chg60 (60-day log change),
event flags ev_fomc / ev_cpi / ev_nfp (1 on the decision row whose held bar, close t+1 -> close t+2, ends on a FOMC decision / CPI release / payrolls release).
Missing input (NaN) makes the clause False, i.e. context 0 ("veto off"); nothing is substituted.

`rules` (exactly as registered):
  risk names (all but GLD/SLV): -1 if vix_z > 1 or epu_z > 1; else +1 if vix_z < 0 and epu_z < 0 and dfii_chg20 <= 0; else +1 on the pre-FOMC day for
  equities only (AMD, AVGO, CEG, CRWV, IREN; not BTC/ETH); else 0.
  GLD/SLV: +1 if gpr_z > 1 or dfii_chg20 < -0.25; else -1 if dfii_chg20 > +0.25 and dxy_chg60 > 0; else 0.
`logit`: one logistic regression per asset group (risk names pooled, GLD/SLV pooled), features = the five inputs + the three event flags (NaN -> 0 after
  train-row standardisation), target = 1[forward 5-day return > 0] with the fill one bar after the decision (C[t+6]/C[t+1] - 1), fitted on the split's
  TRAIN rows only (CPCV purged + embargoed). Output +1 if p > 0.55, -1 if p < 0.45, else 0.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

EQUITIES = ["AMD", "AVGO", "CEG", "CRWV", "IREN"]
METALS = ["GLD", "SLV"]
FEATS = ["vix_z", "epu_z", "gpr_z", "dfii_chg20", "dxy_chg60", "ev_fomc", "ev_cpi", "ev_nfp"]
P_UP, P_DOWN = 0.55, 0.45
FWD, FILL = 5, 1


def groups(names) -> dict[str, list[str]]:
    return {"risk": [n for n in names if n not in METALS], "metals": [n for n in names if n in METALS]}


def rules_group(inp: pd.DataFrame, group: str, equities: bool) -> tuple[pd.Series, pd.Series]:
    """(context, reason) for one asset of `group` ('risk' or 'metals'); `equities` enables the pre-FOMC clause."""
    idx = inp.index
    c = pd.Series(0.0, index=idx)
    why = pd.Series("none", index=idx, dtype=object)
    if group == "risk":
        neg = (inp.vix_z > 1) | (inp.epu_z > 1)
        pos = (inp.vix_z < 0) & (inp.epu_z < 0) & (inp.dfii_chg20 <= 0)
        pre = (inp.ev_fomc > 0) if equities else pd.Series(False, index=idx)
        c[pre] = 1.0
        why[pre] = "pre_fomc"
        c[pos] = 1.0
        why[pos] = "calm: vix_z<0, epu_z<0, dfii20<=0"
        c[neg] = -1.0
        why[neg] = np.where((inp.vix_z > 1)[neg], "stress: vix_z>1", "stress: epu_z>1")
    else:
        dn = (inp.dfii_chg20 > 0.25) & (inp.dxy_chg60 > 0)
        up = (inp.gpr_z > 1) | (inp.dfii_chg20 < -0.25)
        c[dn] = -1.0
        why[dn] = "real rates up and dollar up"
        c[up] = 1.0
        why[up] = np.where((inp.gpr_z > 1)[up], "gpr_z>1", "dfii20<-0.25")
    return c, why


def rules_context(inp: pd.DataFrame, names) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Context and reason frames (index = inp.index, columns = names) under the `rules` config."""
    c, w = {}, {}
    for a in names:
        grp = "metals" if a in METALS else "risk"
        c[a], w[a] = rules_group(inp, grp, equities=a in EQUITIES)
    return pd.DataFrame(c)[list(names)], pd.DataFrame(w)[list(names)]


def forward_up(C: pd.DataFrame, avail: pd.DataFrame) -> np.ndarray:
    """(T, A) 1.0 if C[t+1+5]/C[t+1]-1 > 0, 0.0 if <= 0, NaN where the asset is unavailable at t or the window is incomplete."""
    r = (C.shift(-(FILL + FWD)) / C.shift(-FILL) - 1.0).to_numpy(float)
    y = np.where(np.isnan(r), np.nan, (r > 0).astype(float))
    return np.where(avail.to_numpy(bool), y, np.nan)


def _design(inp: pd.DataFrame) -> np.ndarray:
    return inp[FEATS].to_numpy(float)


def logit_context(inp: pd.DataFrame, C: pd.DataFrame, avail: pd.DataFrame, train_pos: np.ndarray, seed: int = 0):
    """Fit one logistic model per asset group on `train_pos` (integer rows of C.index) and return (context, reason, p) frames for every row.
    Standardisation uses train rows only; NaN features are set to 0 (the standardised mean)."""
    from sklearn.linear_model import LogisticRegression
    names = list(C.columns)
    X = _design(inp.reindex(C.index))
    Y = forward_up(C, avail)
    A = avail.to_numpy(bool)
    c = pd.DataFrame(0.0, index=C.index, columns=names)
    p = pd.DataFrame(np.nan, index=C.index, columns=names)
    why = pd.DataFrame("logit_neutral", index=C.index, columns=names, dtype=object)
    for g, members in groups(names).items():
        cols = [names.index(a) for a in members]
        Xtr, ytr = [], []
        for j in cols:
            ok = ~np.isnan(Y[train_pos, j])
            Xtr.append(X[train_pos][ok])
            ytr.append(Y[train_pos, j][ok])
        Xtr, ytr = np.vstack(Xtr), np.concatenate(ytr)
        if len(ytr) < 200 or len(np.unique(ytr)) < 2:
            continue
        mu, sd = np.nanmean(Xtr, axis=0), np.nanstd(Xtr, axis=0)
        mu, sd = np.nan_to_num(mu), np.where(np.nan_to_num(sd) > 1e-12, sd, 1.0)
        z = lambda M: np.nan_to_num((M - mu) / sd, nan=0.0)  # noqa: E731
        m = LogisticRegression(C=1.0, max_iter=500, random_state=seed)
        m.fit(z(Xtr), ytr)
        pg = m.predict_proba(z(X))[:, 1]
        for a in members:
            p[a] = np.where(A[:, names.index(a)], pg, np.nan)
            up, dn = (p[a] > P_UP), (p[a] < P_DOWN)
            c.loc[up, a] = 1.0
            c.loc[dn, a] = -1.0
            why.loc[up, a] = "logit_up"
            why.loc[dn, a] = "logit_down"
    return c, why, p
