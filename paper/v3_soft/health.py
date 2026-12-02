"""Breakage checks for the V3-H12 soft paper track (T5.8b). They detect breakage only; a pass says nothing about edge (D-012, D-037)."""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from regime import macro_context as MC
from stack import confluence as X
from trend import quant_v3 as Q
from validation import weekly_harness as WH

TOL = 1e-9
COST_LIMIT = 3.0


def reference_weights(C, avail, inp, Z, train_pos) -> pd.DataFrame:
    """The backtest functions, assembled the way scripts/run_v3_h12.py does it, on the same data. The only live adaptation is the same one as in model.py: a
    partial last week is not a rebalance week, so quant weights are computed on the rows through the last Friday (if the last row is not one) and held."""
    names = list(C.columns)
    vl, vs = Q.veto_flags(Z.reindex(C.index), names)
    fr = np.flatnonzero(C.index.weekday == 4)
    n = len(C) if C.index[-1].weekday() == 4 else fr[-1] + 1
    Wq = WH.apply_book_rules(Q.quant_weights(C.iloc[:n], C.iloc[:n], vl.iloc[:n], vs.iloc[:n])[0]).reindex(C.index).ffill().fillna(0.0)
    c, why, _ = MC.logit_context(inp, C, avail, train_pos)
    return X.simulate(Wq, c, why, C, X.sigma20(C), "soft", qlabel="raw")[0]


def trade_cost_ratio(cost_parts: dict, D: pd.DataFrame, rows) -> np.ndarray:
    """(fee + slippage) / |weight change| for every asset-row with a trade."""
    out = []
    for a, cp in cost_parts.items():
        dw = D[a].diff().fillna(D[a]).abs().reindex(rows)
        tc = (cp["fee"] + cp["slippage"]).reindex(rows)
        m = dw > 1e-9
        out += list((tc[m] / dw[m]).to_numpy())
    return np.array(out, float)


def checks(b, res) -> list[tuple[str, bool, str]]:
    dec, C, t = res["dec"], b.C, res["t"]
    out = []
    # 1. live weights equal the backtest function's weights on the same data
    ref = reference_weights(C, b.avail, b.inp, b.Z, np.arange(b.p0, len(C)))
    diff = float((dec["W"] - ref).abs().to_numpy().max())
    fri = np.flatnonzero(C.index.weekday == 4)
    ref_row = t if C.index[-1].weekday() == 4 else int(fri[-1])
    held = float((dec["Wq"].iloc[t] - dec["Wq"].iloc[ref_row]).abs().max())
    out.append(("live weights = backtest-function weights (all rows, tol 1e-9)", diff < TOL and held < TOL, f"max |diff| {diff:.2e}; partial-week hold diff {held:.2e}"))
    # 2. no NaN
    last = dec["W"].iloc[t]
    led = res["ledger"]
    bad = int(last.isna().sum()) + int(led[["weight", "reason", "kind", "asset", "date"]].isna().sum().sum())
    st = led[led.kind == "settled"]
    bad += int(st[["fill_price", "gross", "costs", "net", "mark_price"]].isna().sum().sum())
    nanw = int(dec["W"].iloc[b.p0:].isna().sum().sum())
    out.append(("no NaN (weights, ledger fields)", bad == 0 and nanw == 0, f"{bad} NaN in the ledger / today's weights, {nanw} in the weight history"))
    # 3. costs within 3x the backtest median
    D, cp = res["D"], res["cost_parts"]
    hist_rows = C.index[b.p0:-3]
    Wd = dec["W"].reindex(columns=D.columns)
    bt_cp = {a: b.cm.costs(Wd[[a]], Wd[[a]].shift(1), b.sigma[[a]], b.adv[[a]], funding=b.f1[[a]]) for a in D.columns}
    bt = trade_cost_ratio(bt_cp, Wd, hist_rows)
    fw = trade_cost_ratio(cp, D, D.index)
    if len(fw) and len(bt):
        f_med, b_med = float(np.median(fw)), float(np.median(bt))
        ok = f_med <= COST_LIMIT * b_med
        detail = f"trade cost per unit turnover: forward median {f_med * 1e4:.2f} bps vs backtest median {b_med * 1e4:.2f} bps ({len(fw)} forward trades, {len(bt)} backtest trades), limit {COST_LIMIT:g}x"
    else:
        ok, detail = True, "no forward trades yet"
    out.append(("trading costs within 3x the backtest median", ok, detail))
    sd = [d for d in D.index if str(d.date()) in set(led.loc[led.kind == "settled", "decision_date"].astype(str))]
    if sd:
        carry = lambda P, rows: np.array([((P[a]["funding"].abs() + P[a]["borrow"]) / D[a].abs().replace(0, np.nan)).reindex(rows).dropna().median() for a in P], float)  # noqa: E731
        fw_c, bt_c = np.nanmedian(carry(cp, sd)), np.nanmedian(carry(bt_cp, hist_rows))
        ok = bool(np.isnan(fw_c) or np.isnan(bt_c) or fw_c <= COST_LIMIT * max(bt_c, 1e-9))
        out.append(("carry (funding + borrow) within 3x the backtest median", ok, f"per unit weight per day: forward {fw_c:.2e} vs backtest {bt_c:.2e}"))
    else:
        out.append(("carry (funding + borrow) within 3x the backtest median", True, "no settled rows yet"))
    return out


def restated(b, res) -> list[str]:
    """Stored past decisions that today's re-simulation would decide differently (informational: the stored decision stays the weight of record)."""
    D, W = res["D"], res["dec"]["W"]
    if len(D) <= 1:
        return []
    d = (D.iloc[:-1] - W.reindex(D.index[:-1]).reindex(columns=D.columns)).abs()
    return [f"{i.date()} {a}: stored {D.loc[i, a]:+.6f} vs re-simulated {W.loc[i, a]:+.6f}" for i in d.index for a in d.columns if d.loc[i, a] > 1e-6]


def write(b, res, out_dir: Path, run_date: pd.Timestamp, sha: str):
    cks = checks(b, res)
    allok = all(ok for _, ok, _ in cks)
    C, t = b.C, res["t"]
    rs = restated(b, res)
    p = out_dir / "health.md"
    hist = []
    if p.exists():
        txt = p.read_text()
        hist = [l for l in txt.split("## History")[-1].splitlines() if l.startswith("| 20") and not l.startswith(f"| {run_date.date()} ")] if "## History" in txt else []
    hist.append(f"| {run_date.date()} | {C.index[t].date()} | {'PASS' if allok else 'FAIL'} | {sha} |")
    md = ["# V3-H12 soft paper track: health", "",
          "Breakage checks only. A pass does not show an edge; no component has passed the pre-registered validation (D-012, D-037). Fake money only.", "",
          f"Latest run: {run_date.date()} | decision bar {C.index[t].date()} | code {sha} | overall **{'PASS' if allok else 'FAIL'}**", "",
          "| check | result | detail |", "|---|---|---|"]
    md += [f"| {n} | {'PASS' if ok else 'FAIL'} | {d} |" for n, ok, d in cks]
    md += ["", f"Stored decisions that today's re-simulation would change (restated, informational): {len(rs)}"] + [f"- {x}" for x in rs[:20]]
    md += ["", "Data warnings: " + ("none" if not b.warnings else "")] + [f"- {w}" for w in b.warnings]
    md += ["", "## History", "", "| run date | decision bar | result | code |", "|---|---|---|---|"] + hist + [""]
    p.write_text("\n".join(md))
    return allok
