"""V2-H9 contestants. Every contestant returns month-end DECISION weights (DataFrame: rows = month-end dates, cols = assets, weights decided at
that close and filled at the next close, held constant until the next month-end). `daily_from_monthly` expands them to daily rows.

ML contestants (lgbm, mlp, gru): rank-demean predictions across available assets, scale gross to 1, then scale to 10% ex-ante vol with the
covariance-free approximation sum(|w| * ewma_vol) (60d EWMA vol, annualised). Fit on the split's train rows only (CPCV purged + embargoed).
"""
from __future__ import annotations

import copy
from dataclasses import dataclass

import numpy as np
import pandas as pd

from stack.leaderboard import features as Fe
from trend import layer_b as B

TGT_VOL = 0.10
NF = len(Fe.NAMES)
SEQ = 63


@dataclass
class Ctx:
    C: pd.DataFrame
    X: np.ndarray        # (T, A, 27)
    avail: np.ndarray    # (T, A)
    y21: np.ndarray
    y5: np.ndarray
    y10: np.ndarray
    vol: np.ndarray      # 60d EWMA annualised vol (T, A)
    me: np.ndarray       # month-end rows


def make_ctx(C: pd.DataFrame) -> Ctx:
    X = Fe.build_features(C)
    avail = ~np.isnan(X[:, :, 0])
    return Ctx(C=C, X=X, avail=avail, y21=Fe.forward_labels(C, avail, 21), y5=Fe.forward_labels(C, avail, 5),
               y10=Fe.forward_labels(C, avail, 10), vol=B.ewma_vol(C).to_numpy(float), me=Fe.month_end_rows(C.index))


def daily_from_monthly(Wm: pd.DataFrame, index: pd.DatetimeIndex) -> pd.DataFrame:
    """Decision weights on every row: month-end weights held until the next month-end; 0 before the first."""
    return Wm.reindex(index.union(Wm.index)).ffill().reindex(index).fillna(0.0)


def scores_to_weights(score: np.ndarray, vol: np.ndarray, tgt: float = TGT_VOL) -> np.ndarray:
    """Rank-demean across available assets, gross 1, then scale so that sum(|w|*vol) = tgt."""
    ok = ~np.isnan(score) & ~np.isnan(vol) & (vol > 0)
    w = np.zeros(len(score))
    if ok.sum() < 2:
        return w
    r = pd.Series(score[ok]).rank().to_numpy()
    r = r - r.mean()
    g = np.abs(r).sum()
    if g <= 0:
        return w
    r = r / g
    risk = float((np.abs(r) * vol[ok]).sum())
    w[ok] = r * (tgt / risk)
    return w


def preds_to_monthly(ctx: Ctx, P: np.ndarray) -> pd.DataFrame:
    """P: (len(me), A) predictions at the month-end rows -> month-end weights."""
    rows = [scores_to_weights(P[k], ctx.vol[m]) for k, m in enumerate(ctx.me)]
    return pd.DataFrame(rows, index=ctx.C.index[ctx.me], columns=ctx.C.columns)


def train_pairs(ctx: Ctx, train_pos: np.ndarray, aux: bool = False):
    """(t, a) pairs on train rows with an available asset and non-NaN main (and aux) labels."""
    m = ctx.avail[train_pos] & ~np.isnan(ctx.y21[train_pos])
    if aux:
        m &= ~np.isnan(ctx.y5[train_pos]) & ~np.isnan(ctx.y10[train_pos])
    t_i, a_i = np.nonzero(m)
    return train_pos[t_i], a_i


# ----------------------------------------------------------------------------------------------- LightGBM (G-Research style)
def lgbm_predict(ctx: Ctx, train_pos: np.ndarray, _runs=None) -> pd.DataFrame:
    import lightgbm as lgb
    t, a = train_pairs(ctx, train_pos)
    P = np.full((len(ctx.me), ctx.X.shape[1]), np.nan)
    if len(t) < 200:
        return preds_to_monthly(ctx, P)
    m = lgb.LGBMRegressor(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=100, subsample=0.8, subsample_freq=1,
                          colsample_bytree=0.7, reg_lambda=1.0, random_state=0, deterministic=True, force_row_wise=True,
                          num_threads=2, verbose=-1)
    m.fit(ctx.X[t, a], ctx.y21[t, a])
    for k, row in enumerate(ctx.me):
        av = ctx.avail[row]
        if av.any():
            P[k, av] = m.predict(ctx.X[row, av])
    return preds_to_monthly(ctx, P)


# ----------------------------------------------------------------------------------------------- MLP (DRW style)
def _stats(ctx: Ctx, t: np.ndarray, a: np.ndarray):
    Xtr = ctx.X[t, a]
    mu, sd = Xtr.mean(axis=0), Xtr.std(axis=0)
    return mu, np.where(sd > 1e-12, sd, 1.0)


def _z(X, mu, sd):
    return np.clip((X - mu) / sd, -5.0, 5.0)


def fit_mlp(Z: np.ndarray, y: np.ndarray, epochs: int = 50, seed: int = 0, bs: int = 512):
    import torch
    from torch import nn
    torch.manual_seed(seed)
    g = torch.Generator().manual_seed(seed)
    net = nn.Sequential(nn.Linear(Z.shape[1], 64), nn.SiLU(), nn.Dropout(0.1), nn.Linear(64, 32), nn.SiLU(), nn.Dropout(0.1),
                        nn.Linear(32, 16), nn.SiLU(), nn.Dropout(0.1), nn.Linear(16, 1))
    opt = torch.optim.AdamW(net.parameters(), lr=1e-3, weight_decay=1e-4)
    Zt = torch.tensor(Z, dtype=torch.float32)
    yt = torch.tensor(y, dtype=torch.float32)
    n = len(yt)
    for _ in range(epochs):
        net.train()
        perm = torch.randperm(n, generator=g)
        for i in range(0, n, bs):
            idx = perm[i:i + bs]
            if len(idx) < 8:
                continue
            p = net(Zt[idx]).squeeze(1)
            yb = yt[idx]
            pc, yc = p - p.mean(), yb - yb.mean()
            corr = (pc * yc).sum() / (torch.sqrt((pc ** 2).sum() * (yc ** 2).sum()) + 1e-8)
            loss = 0.6 * ((p - yb) ** 2).mean() + 0.4 * (1.0 - corr)
            opt.zero_grad()
            loss.backward()
            opt.step()
    net.eval()
    return net


def mlp_predict(ctx: Ctx, train_pos: np.ndarray, _runs=None, epochs: int = 50) -> pd.DataFrame:
    import torch
    t, a = train_pairs(ctx, train_pos)
    P = np.full((len(ctx.me), ctx.X.shape[1]), np.nan)
    if len(t) < 200:
        return preds_to_monthly(ctx, P)
    mu, sd = _stats(ctx, t, a)
    y = ctx.y21[t, a]
    ys = y.std() or 1.0
    net = fit_mlp(_z(ctx.X[t, a], mu, sd), y / ys, epochs=epochs)
    with torch.no_grad():
        for k, row in enumerate(ctx.me):
            av = ctx.avail[row]
            if av.any():
                P[k, av] = net(torch.tensor(_z(ctx.X[row, av], mu, sd), dtype=torch.float32)).squeeze(1).numpy()
    return preds_to_monthly(ctx, P)


# ----------------------------------------------------------------------------------------------- GRU + online (Jane Street style)
def _gru_net(nf: int = NF, hidden: int = 32):
    import torch
    from torch import nn

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.gru = nn.GRU(nf, hidden, num_layers=1, batch_first=True)
            self.head = nn.Sequential(nn.Linear(hidden, 16), nn.SiLU(), nn.Linear(16, 3))  # [main 21d, aux 5d, aux 10d]

        def forward(self, x):
            o, _ = self.gru(x)
            return self.head(o[:, -1])

    return Net()


def _seq_tensor(ctx: Ctx, mu, sd):
    """(T+SEQ-1, A, F) standardised features with SEQ-1 zero rows prepended; unavailable -> 0 (the train mean)."""
    import torch
    Z = np.nan_to_num(_z(ctx.X, mu, sd), nan=0.0)
    pad = np.zeros((SEQ - 1,) + Z.shape[1:])
    return torch.tensor(np.concatenate([pad, Z], axis=0), dtype=torch.float32)


def _windows(Zt, t: np.ndarray, a: np.ndarray):
    import torch
    idx = torch.tensor(t[:, None] + np.arange(SEQ)[None, :])
    return Zt[idx, torch.tensor(a)[:, None]]


def _gru_loss(out, y3):
    main = ((out[:, 0] - y3[:, 0]) ** 2).mean()
    aux = 0.5 * (((out[:, 1] - y3[:, 1]) ** 2).mean() + ((out[:, 2] - y3[:, 2]) ** 2).mean())  # mean of the two aux MSEs
    return main + 0.5 * aux


def fit_gru(Zt, t, a, Y3, epochs: int = 10, seed: int = 0, bs: int = 256):
    import torch
    torch.manual_seed(seed)
    g = torch.Generator().manual_seed(seed)
    net = _gru_net()
    opt = torch.optim.AdamW(net.parameters(), lr=5e-4, weight_decay=0.01)
    Yt = torch.tensor(Y3, dtype=torch.float32)
    n = len(t)
    for _ in range(epochs):
        net.train()
        perm = torch.randperm(n, generator=g).numpy()
        for i in range(0, n, bs):
            idx = perm[i:i + bs]
            if len(idx) < 8:
                continue
            out = net(_windows(Zt, t[idx], a[idx]))
            loss = _gru_loss(out, Yt[idx])
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
    net.eval()
    return net


def _predict_rows(net, Zt, ctx: Ctx, row: int) -> np.ndarray:
    import torch
    out = np.full(ctx.X.shape[1], np.nan)
    av = np.nonzero(ctx.avail[row])[0]
    if len(av):
        with torch.no_grad():
            net.eval()
            out[av] = net(_windows(Zt, np.full(len(av), row), av))[:, 0].numpy()
    return out


def gru_online_run(base_net, Zt, ctx: Ctx, ystd: np.ndarray, run: tuple[int, int], lr: float = 3e-4) -> dict[int, np.ndarray]:
    """Walk the month-ends inside run=(first_row, last_row) in order: predict with the current model, THEN take one AdamW step (lr 3e-4)
    on the labels that matured since the previous month-end (window closed strictly before the decision row, window start inside the run).
    Returns {month-end row: predictions (A,)}."""
    import torch
    net = copy.deepcopy(base_net)
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=0.01)
    T = len(ctx.C)
    allrows = np.arange(T)
    preds = {}
    me = ctx.me
    for k, m in enumerate(me):
        if m < run[0] or m > run[1]:
            continue
        preds[int(m)] = _predict_rows(net, Zt, ctx, m)
        prev = int(me[k - 1]) if k > 0 else 0
        rows = Fe.newly_matured(allrows, prev, int(m), min_row=run[0])
        if not len(rows):
            continue
        ok = ctx.avail[rows] & ~np.isnan(ctx.y21[rows]) & ~np.isnan(ctx.y5[rows]) & ~np.isnan(ctx.y10[rows])
        ti, ai = np.nonzero(ok)
        if not len(ti):
            continue
        t, a = rows[ti], ai
        Y3 = np.stack([ctx.y21[t, a], ctx.y5[t, a], ctx.y10[t, a]], axis=1) / ystd
        net.train()
        loss = _gru_loss(net(_windows(Zt, t, a)), torch.tensor(Y3, dtype=torch.float32))
        opt.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        opt.step()
    return preds


def contiguous_runs(pos: np.ndarray) -> list[tuple[int, int]]:
    pos = np.sort(pos)
    cut = np.nonzero(np.diff(pos) > 1)[0]
    starts = np.r_[pos[0], pos[cut + 1]]
    ends = np.r_[pos[cut], pos[-1]]
    return [(int(s), int(e)) for s, e in zip(starts, ends)]


def gru_predict(ctx: Ctx, train_pos: np.ndarray, test_pos: np.ndarray, epochs: int = 10, online: bool = True) -> pd.DataFrame:
    t, a = train_pairs(ctx, train_pos, aux=True)
    P = np.full((len(ctx.me), ctx.X.shape[1]), np.nan)
    if len(t) < 200:
        return preds_to_monthly(ctx, P)
    mu, sd = _stats(ctx, t, a)
    Zt = _seq_tensor(ctx, mu, sd)
    ystd = np.array([ctx.y21[t, a].std(), ctx.y5[t, a].std(), ctx.y10[t, a].std()])
    ystd = np.where(ystd > 0, ystd, 1.0)
    Y3 = np.stack([ctx.y21[t, a], ctx.y5[t, a], ctx.y10[t, a]], axis=1) / ystd
    net = fit_gru(Zt, t, a, Y3, epochs=epochs)
    for k, m in enumerate(ctx.me):
        P[k] = _predict_rows(net, Zt, ctx, m)
    if online:
        kpos = {int(m): k for k, m in enumerate(ctx.me)}
        for run in contiguous_runs(test_pos):
            for m, pr in gru_online_run(net, Zt, ctx, ystd, run).items():
                P[kpos[m]] = pr
    return preds_to_monthly(ctx, P)


# ----------------------------------------------------------------------------------------------- Hull bounded Kelly
KELLY_GRID = [(k, s) for k in (0.5, 1.0) for s in (50.0, 100.0)]


def kelly_raw(mu: np.ndarray, var: np.ndarray, k: float, s: float) -> np.ndarray:
    """w = clip(1 + k*tanh(mu/(var*s)), 0, 2) / N over assets with mu and var > 0 available; 0 elsewhere. Values lie in [0, 2/N]."""
    ok = ~np.isnan(mu) & ~np.isnan(var) & (var > 0)
    w = np.zeros(len(mu))
    n = int(ok.sum())
    if n:
        w[ok] = np.clip(1.0 + k * np.tanh(mu[ok] / (var[ok] * s)), 0.0, 2.0) / n
    return w


def kelly_path(ctx: Ctx, k: float, s: float) -> pd.DataFrame:
    r = ctx.C.pct_change(fill_method=None)
    mu = r.rolling(252, min_periods=252).mean().to_numpy(float)
    var = r.rolling(63, min_periods=63).var().to_numpy(float)
    prev = np.zeros(ctx.C.shape[1])
    rows = []
    for m in ctx.me:
        w = kelly_raw(mu[m], var[m], k, s)
        v = ctx.vol[m]
        ok = (w > 0) & ~np.isnan(v) & (v > 0)
        w2 = np.zeros_like(w)
        if ok.any():
            w2[ok] = w[ok] * (TGT_VOL / float((w[ok] * v[ok]).sum()))
        new = 0.75 * w2 + 0.25 * prev
        rows.append(new)
        prev = new
    return pd.DataFrame(rows, index=ctx.C.index[ctx.me], columns=ctx.C.columns)


# ----------------------------------------------------------------------------------------------- Hull 4th place reversal + brake
def reversal_monthly(ctx: Ctx, brake_dd: float = 0.10, lookback: int = 63) -> pd.DataFrame:
    C = ctx.C
    T, A = C.shape
    r1 = np.nan_to_num(C.pct_change(fill_method=None).to_numpy(float), nan=0.0)
    r21 = (C / C.shift(21) - 1.0).to_numpy(float)
    W = np.zeros((T, A))
    rows = []
    for m in ctx.me:
        w = scores_to_weights(-r21[m], ctx.vol[m])
        # book gross return realised through row m: position held at row s was decided at s-2 (decide, fill next close, earn the one after)
        pos = np.zeros((T, A))
        pos[2:] = W[:-2]
        g = (pos[: m + 1] * r1[: m + 1]).sum(axis=1)[-lookback:]
        eq = np.cumprod(1.0 + g)
        peak = max(1.0, float(eq.max())) if len(eq) else 1.0
        dd = (eq[-1] / peak - 1.0) if len(eq) else 0.0
        if dd < -brake_dd:
            w = w * 0.5
        W[m:] = w
        rows.append(w)
    return pd.DataFrame(rows, index=C.index[ctx.me], columns=C.columns)


# ----------------------------------------------------------------------------------------------- Layer B trend, monthly
def trend_monthly(ctx: Ctx) -> pd.DataFrame:
    """Layer B rule (trend_signal + ewma_vol + target_weights), re-decided at month-ends only (no 25% hysteresis band)."""
    tw, _ = B.target_weights(ctx.C)
    return tw.iloc[ctx.me].fillna(0.0)


def benchmark_monthly(ctx: Ctx, kind: str) -> pd.DataFrame:
    """Benchmark decision weights at month-ends: 'ew' = 1/N over available assets; '6040' = 0.6 BTC / 0.4 GLD (same execution and costs)."""
    cols = list(ctx.C.columns)
    W = pd.DataFrame(0.0, index=ctx.C.index[ctx.me], columns=cols)
    if kind == "ew":
        av = ctx.avail[ctx.me].astype(float)
        n = av.sum(axis=1, keepdims=True)
        W.loc[:, :] = np.divide(av, n, out=np.zeros_like(av), where=n > 0)
    else:
        W["BTC"], W["GLD"] = 0.6, 0.4
    return W
