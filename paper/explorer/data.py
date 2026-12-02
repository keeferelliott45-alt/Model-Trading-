"""Model Explorer data layer (T5.7a, D-048): turns cached outputs into the JSON the page inlines. No new trial, nothing is tuned.

The book is V3-H12 soft (raw quant + logit macro, the in-split choice in all 45 splits of reports/v3_h12.md). Its daily out-of-sample series and weights are rebuilt
with the frozen code exactly as scripts/run_v3_h12.py does (45 per-split logit fits, about 25 s) and cached in data/explorer_cache.pkl (gitignored); every number is
a recomputation of a registered configuration, not a new configuration.
"""
from __future__ import annotations

import json
import os
import pickle
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "explorer_cache.pkl"
REPORTS = ROOT / "reports"
PAPER = ROOT / "paper" / "v3_soft"
LABELS = ("1m", "3m", "6m", "12m")
EVENTS = [("2020-03 crash", "2020-03-01", "2020-03-31"), ("2022 drawdown", "2022-01-01", "2022-12-31"), ("2024-08 shock", "2024-08-01", "2024-08-31")]
NOTE_BT = "Backtest rows are the union of the calls taken in the 45 out-of-sample splits (n splits = in how many of them the identical call occurred)."


def compute_series(force: bool = False) -> dict:
    """OOS daily nets (base) for H12 soft, H11 raw and the equal-weight basket, H12 OOS-mean weights, prices. Cached."""
    if CACHE.exists() and not force:
        return pickle.loads(CACHE.read_bytes())
    os.environ.setdefault("OMP_NUM_THREADS", "2")
    from connectors import macro_v3 as M
    from regime import macro_context as MC
    from stack import confluence as X
    from trend import quant_v3 as Q
    from validation import weekly_harness as WH
    H = WH.Harness()
    inp, Z = M.macro_inputs(H.C.index), M.veto_inputs(H.C.index)
    vl, vs = Q.veto_flags(Z, H.names)
    Wq = WH.apply_book_rules(Q.quant_weights(H.C, H.C, vl, vs)[0])
    sig20 = X.sigma20(H.C)
    Ws, wsum, cnt = [], np.zeros((len(H.ev), len(H.names))), np.zeros(len(H.ev))
    for s in H.splits:
        c, why, _ = MC.logit_context(inp, H.C, H.avail, H.p0 + s.train_idx)
        W, _ = X.simulate(Wq, c, why, H.C, sig20, "soft", qlabel="raw")
        Ws.append(W)
        wsum[s.test_idx] += W.reindex(columns=H.names).to_numpy()[H.p0 + s.test_idx]
        cnt[s.test_idx] += 1
    r12, r11 = H.evaluate(Ws), H.evaluate(Wq)
    earn = H.earn_index()
    out = {"h12": r12["series"]["base"].set_axis(earn), "h11": r11["series"]["base"].set_axis(earn), "ew": H.ew_net().reindex(H.ev).set_axis(earn),
           "weights": pd.DataFrame(wsum / np.where(cnt > 0, cnt, np.nan)[:, None], index=H.ev, columns=H.names), "C": H.C, "names": H.names,
           "ev_last": H.ev[-1]}
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_bytes(pickle.dumps(out))
    return out


# ---------------------------------------------------------------------------------------------------------- votes and reasons
def vote_frames(C: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """sign(P[t-5]/P[t-5-L]-1) per lookback, using prices <= t-5 only (Layer B rule)."""
    from trend import layer_b as B
    Ps = C.shift(B.SKIP)
    return {lab: np.sign(Ps / Ps.shift(L) - 1.0) for lab, L in zip(LABELS, B.LOOKBACKS)}


def votes_at(V: dict, asset: str, date) -> dict:
    return {lab: (None if not np.isfinite(V[lab].at[date, asset]) else int(V[lab].at[date, asset])) for lab in LABELS}


def vote_text(side: str, votes: dict) -> str:
    """Plain-English trend reason. 'k of n' counts the votes that point the same way as the position."""
    want = 1 if side == "long" else -1
    n = sum(v is not None for v in votes.values())
    k = sum(v == want for v in votes.values())
    return f"Trend {'up' if want > 0 else 'down'} on {k} of {n} lookbacks"


def call_reason(r, V) -> str:
    v = votes_at(V, r.asset, pd.Timestamp(r.entry_date))
    return f"{vote_text(r.side, v)}; {r.macro_reason}"


# ---------------------------------------------------------------------------------------------------------- calls
def load_calls(V, as_of: pd.Timestamp) -> list[dict]:
    bt = pd.read_csv(REPORTS / "v3_h12_calls.csv")
    bt = bt[bt.config == "soft"].copy()
    rows = []
    for r in bt.itertuples():
        if pd.Timestamp(r.entry_date) > as_of:
            continue
        rows.append({"src": "backtest", "asset": r.asset, "side": r.side, "entry": r.entry_date, "exit": None if r.exit_reason == "time" else r.exit_date,
                     "exit_reason": r.exit_reason, "exit_detail": r.exit_detail, "pnl": float(r.pnl_after_costs_frac_nav) * 1e4, "n": int(r.n_splits),
                     "why": call_reason(r, V), "w": float(r.entry_weight)})
    fp = PAPER / "calls.csv"
    if fp.exists() and fp.stat().st_size:
        for r in pd.read_csv(fp).itertuples():
            rows.append({"src": "forward", "asset": r.asset, "side": r.side, "entry": r.entry_date, "exit": r.exit_date, "exit_reason": r.exit_reason, "exit_detail": r.exit_detail,
                         "pnl": float(r.pnl_after_costs_frac_nav) * 1e4, "n": 1, "why": call_reason(r, V), "w": float(r.entry_weight)})
    return rows


def reconcile_forward(calls: pd.DataFrame, ledger: pd.DataFrame, tol: float = 1e-6) -> float:
    """Max |call pnl - sum of the ledger's settled net over the rows the call was held|, over closed forward calls. A flip's exit row belongs to the new call."""
    stl = ledger[ledger.kind == "settled"].set_index(["asset", "decision_date"])["net"]
    worst = 0.0
    for r in calls.itertuples():
        keys = [k for k in stl.index if k[0] == r.asset and r.entry_date <= k[1] and (k[1] < r.exit_date if r.exit_detail == "quant flip" else k[1] <= r.exit_date)]
        worst = max(worst, abs(float(sum(stl[k] for k in keys)) - r.pnl_after_costs_frac_nav))
    return worst


# ---------------------------------------------------------------------------------------------------------- benchmark panel
def benchmark_rows() -> list[dict]:
    out, seen = [], set()
    for f in sorted(REPORTS.glob("v3_h1*.md")) + [REPORTS / "v2_h9_leaderboard.md"]:
        if not f.exists():
            continue
        head = None
        for line in f.read_text().splitlines():
            if not line.startswith("|"):
                head = None
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if any("median split Sharpe" in c for c in cells):
                head = cells
                continue
            if head is None or set(line.replace("|", "").strip()) <= set("-"):
                continue
            g = lambda key: next((cells[i] for i, h in enumerate(head) if h.startswith(key)), "n/a")  # noqa: E731
            row = {"book": cells[0], "report": f.name, "sharpe": g("median split Sharpe"), "pos": g("splits positive"), "x2": g("costs x2"), "dd": g("max drawdown"),
                   "dsr": g("DSR")}
            k = (row["book"], row["sharpe"], row["pos"], row["x2"])
            if k not in seen:
                seen.add(k)
                out.append(row)
    return out


# ---------------------------------------------------------------------------------------------------------- assembly
def latest_state() -> dict:
    fs = sorted((PAPER / "state").glob("*.json"))
    st = json.loads(fs[-1].read_text()) if fs else {}
    for a in st.get("assets", {}).values():          # first-run wording ("context is against it (supportive (+1))") read as a contradiction; restate from the fields
        if a["gate"] == "blocked by macro":
            a["reason"] = (f"Blocked by macro: trend says {'long' if a['quant_sign'] > 0 else 'short'} but the macro model leans "
                           f"{'long' if a['macro_c'] > 0 else 'short'} ({a['macro_c']:+d}).")
    return st


def window_summary(S: dict, a: str, b: str, label: str) -> dict:
    W, h12, h11, ew = S["weights"], S["h12"], S["h11"], S["ew"]
    a, b = pd.Timestamp(a), pd.Timestamp(b)
    comp = lambda s: float((1 + s.loc[a:b].dropna()).prod() - 1) * 100  # noqa: E731
    w = W.loc[:b]
    before = W.loc[:a - pd.Timedelta(days=1)].iloc[-1] if len(W.loc[:a - pd.Timedelta(days=1)]) else W.iloc[0] * np.nan
    during = W.loc[a:b].mean()
    after = W.loc[:b].iloc[-1]
    f = lambda s: {k: (None if not np.isfinite(v) else round(float(v) * 100, 3)) for k, v in s.items()}  # noqa: E731
    return {"label": label, "from": str(a.date()), "to": str(b.date()), "before": f(before), "during": f(during), "after": f(after),
            "pnl": {"h12": round(comp(h12), 2), "h11": round(comp(h11), 2), "ew": round(comp(ew), 2)}}


def build_payload() -> dict:
    S = compute_series()
    C = S["C"]
    st = latest_state()
    as_of = pd.Timestamp(st["decision_bar"]) if st else C.index[-1]
    V = vote_frames(C)
    eq = pd.concat({"h12": S["h12"], "h11": S["h11"], "ew": S["ew"]}, axis=1).dropna()
    curve = (1 + eq).cumprod()
    dd = curve / curve.cummax() - 1
    m = (1 + S["h12"].dropna()).groupby([S["h12"].dropna().index.year, S["h12"].dropna().index.month]).prod() - 1
    heat = {f"{y}-{mo:02d}": round(float(v) * 100, 2) for (y, mo), v in m.items()}
    prices, wts = {}, {}
    for a in S["names"]:
        p = C[a].dropna()
        prices[a] = {"d": [str(x.date()) for x in p.index], "p": [round(float(x), 4) for x in p]}
        w = S["weights"][a].dropna()
        wts[a] = {"d": [str(x.date()) for x in w.index], "w": [round(float(x) * 100, 3) for x in w]}
    last = as_of
    events = [window_summary(S, a, b, lab) for lab, a, b in EVENTS] + [window_summary(S, str(last - pd.Timedelta(days=91))[:10], str(S["weights"].index[-1].date()), "last 3 months of the backtest")]
    led = pd.read_csv(PAPER / "ledger.csv") if (PAPER / "ledger.csv").exists() else pd.DataFrame()
    fwd = []
    if len(led):
        dd_ = led[led.kind == "decision"]
        fwd = [{"fill": r.date, "dec": r.decision_date, "asset": r.asset, "w": round(float(r.weight) * 100, 4), "gate": r.gate, "why": r.reason} for r in dd_.itertuples()]
    return {"as_of": str(as_of.date()), "state": st, "names": S["names"], "prices": prices, "weights": wts,
            "curve": {"d": [str(x.date()) for x in curve.index], **{k: [round(float(v), 5) for v in curve[k]] for k in curve}},
            "dd": {"d": [str(x.date()) for x in dd.index], **{k: [round(float(v) * 100, 3) for v in dd[k]] for k in dd}}, "heat": heat, "events": events,
            "calls": load_calls(V, as_of), "bench": benchmark_rows(), "forward": fwd, "note_bt": NOTE_BT, "ev_last": str(S["ev_last"].date())}
