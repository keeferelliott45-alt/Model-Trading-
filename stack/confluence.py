"""V3-H12 confluence gate (prereg v3): hold the quant position only when it agrees with the macro context, with a volatility stop on every call.

Inputs per asset and decision row t: quant weight q (H11, after D-040/D-041 book rules; sign = direction) and macro context c in {-1, 0, +1} (H10).
  strict: hold q only when sign(q) = c (so c = 0 means flat).
  soft:   hold q unless c = -sign(q).
Stop: a call opens when the gated position goes from flat to non-zero (decision row t, filled at the close of t+1; entry price = close t+1). At every later row u the
  loss from entry side x (C[u] / C[t+1] - 1) is compared with -2 x sigma_20d(t) x sqrt(5), sigma_20d = std of the last 20 daily returns through the ENTRY decision row. If it is
  breached at the close of u, the weight at row u is set to 0 (fill at u+1, the 1-bar delay) and the call is a stop-out. After a stop-out there is no re-entry in that asset until sign(q)
  differs from the stopped sign or 5 rows have passed.
Other exits: 'signal' = the quant sign went flat or flipped, or the gate closed (exit_detail says which); a quant flip re-enters on the new side in the same row if the gate allows it.
  'time' = call still open at the last row of the sample.
Call P&L = sum over the call's rows [entry row, exit row] of position x R1 - that asset's costs (fee + slippage + funding / borrow), as a fraction of NAV.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

STOP_K = 2.0
STOP_H = 5
BLOCK_ROWS = 5
EPS = 1e-12


def sigma20(C: pd.DataFrame) -> pd.DataFrame:
    """Std of the last 20 daily returns, through row t."""
    return C.pct_change(fill_method=None).rolling(20, min_periods=15).std()


def _ok(mode: str, qs: int, cs: float) -> bool:
    if qs == 0:
        return False
    return cs == qs if mode == "strict" else cs != -qs


def simulate(Wq: pd.DataFrame, c: pd.DataFrame, why: pd.DataFrame, C: pd.DataFrame, sig20: pd.DataFrame, mode: str, qlabel: str = "trend",
             block_rows: int = BLOCK_ROWS):
    """Gate + stop on decision weights. Returns (gated weights DataFrame, calls DataFrame)."""
    assert mode in ("strict", "soft")
    names = list(Wq.columns)
    idx = Wq.index
    T = len(idx)
    Q = Wq.to_numpy(float)
    Cv = c.reindex(index=idx, columns=names).fillna(0.0).to_numpy(float)
    Wy = why.reindex(index=idx, columns=names).to_numpy(object)
    PX = C.reindex(index=idx, columns=names).to_numpy(float)
    S20 = sig20.reindex(index=idx, columns=names).to_numpy(float)
    out = np.zeros_like(Q)
    calls = []

    for j, a in enumerate(names):
        cur = None            # open call dict
        blocked, stop_row, stop_sign = False, -1, 0

        def open_call(t, qs):
            fill = t + 1
            epx = PX[fill, j] if fill < T else np.nan
            thr = STOP_K * S20[t, j] * np.sqrt(STOP_H) if np.isfinite(S20[t, j]) else np.nan
            return {"asset": a, "side": qs, "entry_row": t, "entry_px": epx, "thr": thr,
                    "quant_reason": f"{qlabel}_trend_{'long' if qs > 0 else 'short'}", "macro_reason": str(Wy[t, j]) if Cv[t, j] != 0 else f"c=0 ({Wy[t, j]})",
                    "entry_c": Cv[t, j], "entry_weight": Q[t, j]}

        def close_call(call, t, reason, detail):
            call.update(exit_row=t, exit_reason=reason, exit_detail=detail)
            calls.append(call)

        for t in range(T):
            q = Q[t, j]
            qs = 0 if abs(q) < EPS else (1 if q > 0 else -1)
            if blocked and (qs != stop_sign or t - stop_row >= block_rows):
                blocked = False
            if cur is not None:
                reason = detail = None
                if t >= cur["entry_row"] + 1 and np.isfinite(cur["thr"]) and np.isfinite(cur["entry_px"]) and np.isfinite(PX[t, j]):
                    if cur["side"] * (PX[t, j] / cur["entry_px"] - 1.0) < -cur["thr"]:
                        reason, detail = "stop", "loss > 2 sigma_20d sqrt(5)"
                if reason is None:
                    if qs != cur["side"]:
                        reason, detail = "signal", ("quant flat" if qs == 0 else "quant flip")
                    elif not _ok(mode, qs, Cv[t, j]):
                        reason, detail = "signal", "macro gate closed"
                if reason is not None:
                    close_call(cur, t, reason, detail)
                    cur = None
                    if reason == "stop":
                        blocked, stop_row, stop_sign = True, t, calls[-1]["side"]
                    elif detail == "quant flip" and _ok(mode, qs, Cv[t, j]):
                        cur = open_call(t, qs)
                        out[t, j] = q
                else:
                    out[t, j] = q
            elif not blocked and _ok(mode, qs, Cv[t, j]):
                cur = open_call(t, qs)
                out[t, j] = q
        if cur is not None:
            close_call(cur, T - 1, "time", "open at end of sample")

    W = pd.DataFrame(out, index=idx, columns=names)
    df = pd.DataFrame(calls)
    if len(df):
        df["entry_date"] = idx[df.entry_row]
        df["exit_date"] = idx[df.exit_row]
        df["entry_fill_date"] = [idx[r + 1] if r + 1 < T else pd.NaT for r in df.entry_row]
        df["exit_fill_date"] = [idx[r + 1] if r + 1 < T else pd.NaT for r in df.exit_row]
    return W, df


def asset_nets(H, W: pd.DataFrame) -> pd.DataFrame:
    """Base-variant net return per asset (position x R1 - that asset's costs) on H.keep rows; the row sums equal H.nets(W)['base'] before the first evaluation row cut."""
    keep = H.keep
    pos = W.reindex(columns=H.names).fillna(0.0).reindex(keep)
    R = H.R1.reindex(keep)
    cols = {}
    for a in H.names:
        p = pos[[a]]
        cst = H.cm.costs(p, p.shift(1), H.sigma.reindex(keep)[[a]], H.adv.reindex(keep)[[a]], funding=H.f1.reindex(keep)[[a]])["total"]
        cols[a] = (p[a] * R[a].fillna(0.0) - cst)
    return pd.DataFrame(cols)


def attach_pnl(calls: pd.DataFrame, an: pd.DataFrame) -> pd.DataFrame:
    """Add `pnl` (fraction of NAV, after costs) to each call: sum of the asset's net over rows entry_row..exit_row (rows beyond `an` count as 0)."""
    if not len(calls):
        return calls.assign(pnl=[])
    cs = an.fillna(0.0).cumsum()
    csv = {a: cs[a].to_numpy() for a in an.columns}
    n = len(an)
    pnl = []
    for r in calls.itertuples():
        e, x = int(r.entry_row), min(int(r.exit_row), n - 1)
        if e >= n:
            pnl.append(0.0)
            continue
        v = csv[r.asset]
        pnl.append(float(v[x] - (v[e - 1] if e > 0 else 0.0)))
    out = calls.copy()
    out["pnl"] = pnl
    return out


def call_metrics(calls: pd.DataFrame, years: float) -> dict:
    """calls/yr (over `years` of test time), hit rate, mean payoff per call (bps of NAV), payoff ratio (mean win / mean |loss|), stop-out rate."""
    if not len(calls):
        return {"calls_yr": 0.0, "hit": np.nan, "payoff_bps": np.nan, "payoff_ratio": np.nan, "stop_rate": np.nan, "n_calls": 0}
    p = calls["pnl"].to_numpy(float)
    win, loss = p[p > 0], p[p <= 0]
    ratio = (win.mean() / abs(loss.mean())) if len(win) and len(loss) and loss.mean() != 0 else np.nan
    return {"calls_yr": len(p) / years, "hit": float((p > 0).mean()), "payoff_bps": float(p.mean() * 1e4), "payoff_ratio": float(ratio),
            "stop_rate": float((calls["exit_reason"] == "stop").mean()), "n_calls": int(len(p))}
