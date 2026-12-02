"""V3-H12 soft, live assembly (T5.8b, D-048). Frozen code only: trend/quant_v3 + regime/macro_context (logit) + stack/confluence (soft gate + stop).

Config = raw quant + logit macro, the in-split choice in all 45 splits of reports/v3_h12.md. No CPCV here: the logit is fitted once on every row whose
5-day forward label is already known at the last closed bar (`logit_context` drops rows with an incomplete window by itself).

Live-only adaptations (each documented, none changes a rule):
- Weekly rebalance: `week_ends` treats the last row of a partial week as a week end, which a live run on a Tuesday must not do. Weights are computed on the
  prices through the last COMPLETE week (Friday row) and held (forward-filled) to the last row.
- Event flags look two rows ahead (calendars are public in advance), so the macro inputs are built on the index extended by two business days.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from regime import macro_context as MC
from stack import confluence as X
from trend import layer_b as B
from trend import quant_v3 as Q
from validation import weekly_harness as WH

MODE = "soft"
QLABEL = "raw"
LOOKBACK_LABELS = ("1m", "3m", "6m", "12m")


def extended_index(index: pd.DatetimeIndex, n: int = 2) -> pd.DatetimeIndex:
    return index.append(pd.bdate_range(index[-1] + pd.offsets.BDay(1), periods=n))


def quant_book(C: pd.DataFrame, vl: pd.DataFrame, vs: pd.DataFrame) -> pd.DataFrame:
    """H11 raw decision weights (veto + D-040/D-041 book rules) on every row of C, using only complete weeks (see module docstring)."""
    idx = C.index
    fridays = np.flatnonzero(idx.weekday == 4)
    # the last row is a true week end only if it is a Friday; otherwise cut at the previous Friday
    cut = len(idx) if idx[-1].weekday() == 4 else (fridays[-1] + 1 if len(fridays) else 0)
    if cut == 0:
        return pd.DataFrame(0.0, index=idx, columns=C.columns)
    Wc = WH.apply_book_rules(Q.quant_weights(C.iloc[:cut], C.iloc[:cut], vl.iloc[:cut], vs.iloc[:cut])[0])
    return Wc.reindex(idx).ffill().fillna(0.0)


def decide(C: pd.DataFrame, avail: pd.DataFrame, inp: pd.DataFrame, Z: pd.DataFrame, train_pos: np.ndarray) -> dict:
    """Full re-simulation through the last row of C. Returns the gated decision weights, quant weights, macro frames, calls and veto flags."""
    names = list(C.columns)
    vl, vs = Q.veto_flags(Z.reindex(C.index), names)
    Wq = quant_book(C, vl, vs)
    c, why, p = MC.logit_context(inp, C, avail, train_pos)
    W, calls = X.simulate(Wq, c, why, C, X.sigma20(C), MODE, qlabel=QLABEL)
    return {"W": W, "Wq": Wq, "c": c, "why": why, "p": p, "calls": calls, "vl": vl, "vs": vs}


def macro_inputs_live(index: pd.DatetimeIndex, M) -> pd.DataFrame:
    """Macro inputs on `index`, event flags included for the last two rows (calendars known in advance)."""
    return M.macro_inputs(extended_index(index)).reindex(index)


# ---------------------------------------------------------------------------------------------------- explanations
def trend_votes(C: pd.DataFrame, t: int) -> pd.DataFrame:
    """+1/-1/NaN per asset and lookback (1m, 3m, 6m, 12m) at row t, with the Layer B 5-row skip."""
    Ps = C.shift(B.SKIP)
    out = {lab: np.sign(Ps / Ps.shift(L) - 1.0).iloc[t] for lab, L in zip(LOOKBACK_LABELS, B.LOOKBACKS)}
    return pd.DataFrame(out)


def logit_drivers(inp: pd.DataFrame, C: pd.DataFrame, avail: pd.DataFrame, train_pos: np.ndarray, t: int, p_ref: pd.DataFrame, seed: int = 0) -> dict:
    """Per asset: the macro feature with the largest |coef x standardised value| at row t. The logit is re-fitted exactly as in MC.logit_context
    (same data, scaling, solver) and its probabilities are asserted equal to `p_ref` (guards against drift of this copy)."""
    from sklearn.linear_model import LogisticRegression
    names = list(C.columns)
    X_ = inp.reindex(C.index)[MC.FEATS].to_numpy(float)
    Y = MC.forward_up(C, avail)
    out = {}
    for g, members in MC.groups(names).items():
        cols = [names.index(a) for a in members]
        Xtr, ytr = [], []
        for j in cols:
            ok = ~np.isnan(Y[train_pos, j])
            Xtr.append(X_[train_pos][ok])
            ytr.append(Y[train_pos, j][ok])
        Xtr, ytr = np.vstack(Xtr), np.concatenate(ytr)
        if len(ytr) < 200 or len(np.unique(ytr)) < 2:
            continue
        mu, sd = np.nanmean(Xtr, axis=0), np.nanstd(Xtr, axis=0)
        mu, sd = np.nan_to_num(mu), np.where(np.nan_to_num(sd) > 1e-12, sd, 1.0)
        z = lambda M_: np.nan_to_num((M_ - mu) / sd, nan=0.0)  # noqa: E731
        m = LogisticRegression(C=1.0, max_iter=500, random_state=seed).fit(z(Xtr), ytr)
        pg = m.predict_proba(z(X_))[:, 1]
        zt = z(X_[t:t + 1])[0]
        contrib = m.coef_[0] * zt
        k = int(np.argmax(np.abs(contrib)))
        for a in members:
            if np.isfinite(p_ref[a].iloc[t]):
                assert abs(pg[t] - p_ref[a].iloc[t]) < 1e-9, "logit driver refit drifted from regime.macro_context"
            out[a] = {"feature": MC.FEATS[k], "value": float(X_[t, k]) if np.isfinite(X_[t, k]) else None, "push": float(contrib[k]),
                      "contrib": {f: float(v) for f, v in zip(MC.FEATS, contrib)}}
    return out


def _fmt_c(v: float) -> str:
    return {1: "supportive (+1)", -1: "against (-1)", 0: "neutral (0)"}[int(v)]


def asset_state(dec: dict, C: pd.DataFrame, avail: pd.DataFrame, inp: pd.DataFrame, drivers: dict, t: int) -> dict:
    """Everything the explorer and the ledger need about one decision row, per asset."""
    votes = trend_votes(C, t)
    W, Wq, c, why, p = dec["W"], dec["Wq"], dec["c"], dec["why"], dec["p"]
    calls = dec["calls"]
    res = {}
    for a in C.columns:
        w, q, cc = float(W[a].iloc[t]), float(Wq[a].iloc[t]), float(c[a].iloc[t])
        qs = 0 if abs(q) < 1e-12 else (1 if q > 0 else -1)
        v = votes.loc[a]
        up = int((v > 0).sum())
        nv = int(v.notna().sum())
        veto = "no new longs (crowded)" if bool(dec["vl"][a].iloc[t]) else ("no new shorts (crowded)" if bool(dec["vs"][a].iloc[t]) else "off")
        if abs(w) > 1e-12:
            gate = "held"
            oc = calls[(calls.asset == a) & (calls.exit_row >= t) & (calls.entry_row <= t)] if len(calls) else calls
            since = str(oc.entry_date.iloc[-1].date()) if len(oc) else "?"
            reason = (f"Held {'long' if w > 0 else 'short'} since {since}: trend {'up' if qs > 0 else 'down'} on {up if qs > 0 else nv - up} of {nv} lookbacks, "
                      f"macro {_fmt_c(cc)}, soft gate lets it through.")
        elif not bool(avail[a].iloc[t]):
            gate, reason = "flat", "Flat: not enough price history yet (needs 252 + 5 rows)."
        elif qs == 0:
            gate, reason = "flat", f"Flat: trend votes are mixed ({up} of {nv} up) or the position is inside the 25% hysteresis band."
        elif cc == -qs:
            gate = "blocked by macro"
            reason = f"Blocked by macro: trend says {'long' if qs > 0 else 'short'} but the macro model leans {'long' if cc > 0 else 'short'} ({int(cc):+d})."
        else:
            gate = "stopped"
            reason = (f"Stopped out: the {'long' if qs > 0 else 'short'} call lost more than 2 x 20-day vol x sqrt(5); "
                      "no re-entry until the trend flips or 5 rows pass.")
        d = drivers.get(a)
        res[a] = {"weight": w, "quant_weight": q, "quant_sign": qs, "votes": {k: (None if not np.isfinite(x) else int(x)) for k, x in v.items()},
                  "veto": veto, "macro_c": int(cc), "macro_reason": str(why[a].iloc[t]), "logit_p": None if not np.isfinite(p[a].iloc[t]) else float(p[a].iloc[t]),
                  "driver": d, "gate": gate, "reason": reason, "vol_60d": float(B.ewma_vol(C)[a].iloc[t]) if np.isfinite(B.ewma_vol(C)[a].iloc[t]) else None}
    return res
