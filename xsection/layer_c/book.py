"""Layer C evaluation portfolio (D-025, D-029): dollar-neutral z-score book, gross 1, with the 38 bps no-trade band.

Rebalance grid = every h hours. Weights decided at label t are filled at the close of bar t+1, so the period return
R[t] = C[t+1+h] / C[t+1] - 1 already contains the 1-bar delay; the book is evaluated with validation.stress.run_book(delay=0).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from validation.costs import CostModel
from validation.stress import run_book
from xsection.layer_c.selection import lgb_params, subsample_rows, time_chunks

BAND = 2 * 0.0019  # 2 x 19 bps = 38 bps (D-025)
CAPITAL = 100_000  # D-022


def target_weights(z: np.ndarray) -> np.ndarray:
    """Weights proportional to the cross-sectional z-score, dollar-neutral, gross 1 (0.5 long, 0.5 short). z: zeros for non-members."""
    w = np.zeros_like(z, dtype=float)
    pos, neg = z > 0, z < 0
    sp, sn = z[pos].sum(), -z[neg].sum()
    if sp > 0 and sn > 0:
        w[pos] = 0.5 * z[pos] / sp
        w[neg] = 0.5 * z[neg] / sn
    return w


def cap_side_gross(w: np.ndarray, cap: float = 0.5) -> np.ndarray:
    """D-040: scale the long side and the short side down proportionally so each gross is <= cap. Never scales up, never flips a sign."""
    w = np.asarray(w, float)
    lg, sg = w[w > 0].sum(), -w[w < 0].sum()
    out = w.copy()
    if lg > cap:
        out[w > 0] = w[w > 0] * (cap / lg)
    if sg > cap:
        out[w < 0] = w[w < 0] * (cap / sg)
    return out


def band_weights(P: np.ndarray, slope, band: float = BAND, cap_sides: bool = True) -> np.ndarray:
    """P: (T, K) predictions, NaN where the asset is not a universe member / has no prediction. slope: scalar or (T,).
    Move an asset from its current to its target weight only if slope * z_i * sign(dw_i) > band; assets leaving the
    universe go to 0 (that trade always happens). Returns (T, K) weights; state starts flat.
    cap_sides (D-040, default True): after the band step each side is scaled down proportionally so long gross <= 0.5 and
    short gross <= 0.5; the scaled weights are what the book holds (they are the state for the next rebalance).
    cap_sides=False reproduces the pre-D-040 book exactly."""
    T, K = P.shape
    slope = np.broadcast_to(np.asarray(slope, float), (T,))
    W = np.zeros((T, K))
    cur = np.zeros(K)
    for i in range(T):
        p = P[i]
        m = ~np.isnan(p)
        z = np.zeros(K)
        if m.sum() >= 2:
            s = p[m].std()
            if s > 0:
                z[m] = (p[m] - p[m].mean()) / s
        tgt = target_weights(z)
        d = tgt - cur
        trade = (slope[i] * z * np.sign(d) > band) | (~m)
        cur = np.where(trade, tgt, cur)
        if cap_sides:
            cur = cap_side_gross(cur)
        W[i] = cur
    return W


def alpha_slope(train_rows: pd.DataFrame, feats: list[str], h: int, target_col: str = "y", resid_col: str = "resid") -> float:
    """D-029: fit the selection LightGBM (200 trees) on chunks 1-6 of this split's training timestamps minus the last h+1
    hours before chunk 7, predict chunk 7, OLS slope of chunk-7 raw residual on the cross-sectional z-score of the predictions."""
    import lightgbm as lgb
    t = train_rows.index.get_level_values("t")
    chunks = time_chunks(t)
    c7_start = chunks[6][0]
    fit_mask = np.asarray(t < c7_start - pd.Timedelta(hours=h + 1))
    d = subsample_rows(train_rows[fit_mask])
    d = d[d[target_col].notna()]
    m = lgb.LGBMRegressor(**lgb_params(0, 200))
    m.fit(d[feats].to_numpy(np.float32), d[target_col].to_numpy(np.float32))
    te = train_rows[np.asarray(t >= c7_start)]
    pred = pd.Series(m.predict(te[feats].to_numpy(np.float32)), index=te.index)
    z = pred.groupby(level="t").transform(lambda s: (s - s.mean()) / s.std() if s.std() > 0 else s * 0.0)
    ok = te[resid_col].notna() & z.notna()
    x, y = z[ok].to_numpy(float), te[resid_col][ok].to_numpy(float)
    xc = x - x.mean()
    return float((xc * (y - y.mean())).sum() / (xc ** 2).sum())


@dataclass
class BookContext:
    """Per-label (all hourly labels) inputs shared by every book of one horizon."""
    h: int
    columns: pd.Index
    R: pd.DataFrame        # period return with the 1h fill delay
    R2: pd.DataFrame       # +1 extra bar of delay
    fund: pd.DataFrame     # funding summed over the holding window (NaN -> 0)
    fund2: pd.DataFrame
    sigma: pd.DataFrame    # trailing 30d daily return std, known at the label
    adv: pd.DataFrame      # trailing 30d mean daily dollar volume, known at the label
    cost_model: CostModel


def period_returns(C: pd.DataFrame, h: int, offset: int = 1) -> pd.DataFrame:
    return C.shift(-(h + offset)) / C.shift(-offset) - 1.0


def funding_window(F: pd.DataFrame, h: int, offset: int = 1) -> pd.DataFrame:
    """Hourly funding stamps t+offset+1 .. t+offset+h summed, NaN -> 0."""
    return F.fillna(0.0).rolling(h).sum().shift(-(h + offset))


def trailing_daily(C: pd.DataFrame, QV: pd.DataFrame):
    """sigma_daily and ADV (USD) from trailing 30 completed days, mapped to hourly labels (no look-ahead)."""
    Cd = C.resample("D").last()
    sig = np.log(Cd).diff().rolling(30, min_periods=20).std().shift(1)
    adv = QV.resample("D").sum(min_count=1).rolling(30, min_periods=20).mean().shift(1)
    adv = adv.where(adv > 0)
    day = C.index.normalize()
    return (sig.reindex(day).set_axis(C.index), adv.reindex(day).set_axis(C.index))


def make_context(C, QV, F, h: int) -> BookContext:
    sig, adv = trailing_daily(C, QV)
    cm = CostModel({c: "hyperliquid" for c in C.columns}, capital=CAPITAL, periods_per_year=8760 / h)
    return BookContext(h, C.columns, period_returns(C, h, 1), period_returns(C, h, 2), funding_window(F, h, 1),
                       funding_window(F, h, 2), sig, adv, cm)


def grid_labels(timestamps, h: int, subset=None) -> pd.DatetimeIndex:
    """Rebalance labels t0, t0+h, ... anchored at the first label of the full history; optionally restricted to `subset`."""
    ts = pd.DatetimeIndex(timestamps)
    hours = ((ts - ts[0]) // pd.Timedelta(hours=1)).to_numpy()
    g = ts[hours % h == 0]
    if subset is not None:
        g = g[g.isin(pd.DatetimeIndex(subset))]
    return g


def _blocks(grid: pd.DatetimeIndex, h: int):
    brk = np.nonzero(np.diff(grid.values) > np.timedelta64(h, "h"))[0] + 1
    return np.split(np.arange(len(grid)), brk)


def run_nets(pred_wide: pd.DataFrame, slope, ctx: BookContext, band: float = BAND, weight_filter=None, cap_sides: bool = True) -> dict:
    """pred_wide: grid-label x coin predictions (NaN = no prediction / non-member). Contiguous blocks start flat.
    weight_filter: optional callable(W DataFrame) -> W applied to each block's band weights (V2-H8 short filter); None = unchanged.
    Returns net period returns {base, costs_x2, delay1} indexed by grid label, plus 'weights'."""
    grid = pred_wide.index
    P = pred_wide.reindex(columns=ctx.columns).to_numpy(float)
    s = slope.reindex(grid).to_numpy(float) if isinstance(slope, pd.Series) else slope
    out = {"base": [], "costs_x2": [], "delay1": []}
    wts = []
    for b in _blocks(grid, ctx.h):
        g = grid[b]
        W = pd.DataFrame(band_weights(P[b], s[b] if isinstance(s, np.ndarray) else s, band, cap_sides), index=g, columns=ctx.columns)
        if weight_filter is not None:
            W = weight_filter(W)
        wts.append(W)
        kw = dict(cost_model=ctx.cost_model, sigma_daily=ctx.sigma.loc[g], adv_usd=ctx.adv.loc[g], delay=0)
        out["base"].append(run_book(W, ctx.R.loc[g], funding=ctx.fund.loc[g], **kw)["net"])
        out["costs_x2"].append(run_book(W, ctx.R.loc[g], funding=ctx.fund.loc[g], cost_multiplier=2.0, **kw)["net"])
        out["delay1"].append(run_book(W, ctx.R2.loc[g], funding=ctx.fund2.loc[g], **kw)["net"])
    res = {k: pd.concat(v) for k, v in out.items()}
    res["weights"] = pd.concat(wts)
    return res


def ann_sharpe(net: pd.Series, h: int) -> float:
    v = net.dropna()
    sd = v.std(ddof=1) if len(v) > 1 else np.nan
    return float(v.mean() / sd * np.sqrt(8760 / h)) if sd and sd > 0 else np.nan
