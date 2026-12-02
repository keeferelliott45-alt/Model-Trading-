"""T5.8b: forward paper track for V3-H12 soft (fake money, breakage detection only, D-012; never an edge claim, D-037).

Run once per day on demand: `python3 paper/v3_soft/run.py [--date YYYY-MM-DD]`. Idempotent per decision bar; ledger.csv and calls.csv are append-only.
Timing (same as the backtest): decide at the close of the last fully closed daily bar t, fill at the close of t+1 (`date` in the ledger = fill date),
settle at the close of t+2 (return C[t+2]/C[t+1]-1, costs D-012/D-014/D-038). So a decision is recorded on the first run after bar t closes and settled on
the first run after bar t+2 closes. Start: first run 2026-12-02, first decision bar 2026-12-01, flat before that (turnover from zero is charged).

ledger.csv rows (append-only, never rewritten): kind=decision (weight + reason, written when decided) and kind=settled (fill price, gross, costs, net, written once
the settling bar has closed). Weights of record are the stored decisions; the model is re-simulated from the start of history each run (logit refitted on all
rows with a known label), and any difference to a stored past decision is reported as `restated` in health.md, never written over.
"""
from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from paper.v3_soft import model as MD  # noqa: E402

DIR = Path(__file__).resolve().parent
START_DATE = pd.Timestamp("2026-12-02")          # first run date (owner/D-048)
DECISION_START = pd.Timestamp("2026-12-01")      # first decision bar: the last bar closed before START_DATE
LEDGER_COLS = ["date", "asset", "weight", "fill_price", "gross", "costs", "net", "reason", "kind", "decision_date", "mark_price", "gate", "macro_c",
               "macro_reason", "run_date", "code_sha"]
CALLS_COLS = ["entry_date", "asset", "side", "quant_reason", "macro_reason", "exit_date", "exit_reason", "pnl_after_costs_frac_nav", "config", "exit_detail",
              "entry_fill_date", "exit_fill_date", "entry_weight", "quant_cfg", "macro_cfg", "n_splits", "code_sha"]
COST_MULT_LIMIT = 3.0
CODE_PATHS = ["paper/v3_soft/model.py", "paper/v3_soft/run.py", "paper/v3_soft/health.py", "trend", "regime", "stack/confluence.py", "connectors/macro_v3.py",
              "validation/weekly_harness.py", "validation/costs.py"]


@dataclasses.dataclass
class Bundle:
    C: pd.DataFrame
    avail: pd.DataFrame
    p0: int
    inp: pd.DataFrame
    Z: pd.DataFrame
    cm: object
    sigma: pd.DataFrame
    adv: pd.DataFrame
    f1: pd.DataFrame
    warnings: list


def code_sha(root: Path = ROOT) -> str:
    try:
        sha = subprocess.run(["git", "rev-parse", "--short=12", "HEAD"], cwd=root, capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--"] + CODE_PATHS, cwd=root, capture_output=True, text=True).stdout.strip()
        return sha + ("-dirty" if dirty else "")
    except Exception:  # noqa: BLE001
        return "unknown"


# ------------------------------------------------------------------------------------------------------------ live data
def load_live(run_date: pd.Timestamp) -> Bundle:
    """Fresh snapshots of every input into data/paper_v3_soft/raw/<run date>/ (the frozen backtest snapshots in data/v3/raw are never touched). A source that
    fails to download falls back to the frozen snapshot and is listed in the warnings (stale input)."""
    from connectors import macro_v3 as M
    from connectors import layerab as L
    from validation import weekly_harness as WH
    warnings: list[str] = []
    frozen = ROOT / "data" / "v3" / "raw"
    live = ROOT / "data" / "paper_v3_soft" / "raw" / run_date.strftime("%Y-%m-%d")
    live.mkdir(parents=True, exist_ok=True)
    M.RAW = live
    orig_snap = M._snap

    def snap(name, fn):
        try:
            return orig_snap(name, fn)
        except Exception as e:  # noqa: BLE001
            warnings.append(f"stale input: {name} download failed ({str(e)[:80]}), frozen snapshot used")
            return pd.read_csv(frozen / f"{name}.csv", index_col=0, parse_dates=True)
    M._snap = snap
    _yf = L.yf_panel
    L.yf_panel = lambda tickers, **kw: _yf(tickers, **{**kw, "max_age_h": 0})   # always a fresh download of the closed bars
    H = WH.Harness()
    idx = H.C.index
    inp = MD.macro_inputs_live(idx, M)
    Z = M.veto_inputs(idx)
    raw, _ = L.yf_panel(list(dict.fromkeys(L.YF.get(n, n) for n in H.names)))
    L.yf_panel = _yf
    last = idx[-1]
    for n in H.names:
        col = L.YF.get(n, n)
        if last not in raw.index or pd.isna(raw.loc[last, col]):
            warnings.append(f"data gap: no provider bar for {n} on {last.date()}; last close carried forward (calendar ffill)")
    return Bundle(H.C, H.avail, H.p0, inp, Z, H.cm, H.sigma, H.adv, H.f1, warnings)


# ------------------------------------------------------------------------------------------------------------ csv helpers
def read_csv(path: Path, cols: list[str]) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame(columns=cols)
    return pd.read_csv(path, dtype={"asset": str})


def append_rows(path: Path, rows: pd.DataFrame, cols: list[str]) -> int:
    """Append-only: rows go to the end of the file; existing bytes are never rewritten."""
    if not len(rows):
        return 0
    new = not path.exists() or path.stat().st_size == 0
    with open(path, "a", newline="") as f:
        rows[cols].to_csv(f, header=new, index=False, float_format="%.10g")
    return len(rows)


# ------------------------------------------------------------------------------------------------------------ core
def fill_date(C: pd.DataFrame, r: int) -> pd.Timestamp:
    return C.index[r + 1] if r + 1 < len(C) else pd.bdate_range(C.index[r] + pd.offsets.BDay(1), periods=1)[0]


def run_core(b: Bundle, out_dir: Path, run_date: pd.Timestamp, sha: str, decision_start: pd.Timestamp = DECISION_START, write_state: bool = True,
             train_end: int | None = None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    C = b.C
    N, t = len(C), len(C) - 1
    names = list(C.columns)
    train_pos = np.arange(b.p0, N)
    dec = MD.decide(C, b.avail, b.inp, b.Z, train_pos)
    W = dec["W"]
    ledger_p, calls_p = out_dir / "ledger.csv", out_dir / "calls.csv"
    led = read_csv(ledger_p, LEDGER_COLS)
    rd = run_date.strftime("%Y-%m-%d")
    have_dec = set(led.loc[led.kind == "decision", "decision_date"].astype(str))

    # ---- 1. decisions for every closed bar since the start that has none yet (a skipped day is recorded late and marked as such)
    drivers = MD.logit_drivers(b.inp, C, b.avail, train_pos, t, dec["p"])
    new_dec = []
    for r in range(t + 1):
        d = C.index[r]
        if d < decision_start or str(d.date()) in have_dec:
            continue
        st = MD.asset_state(dec, C, b.avail, b.inp, drivers if r == t else {}, r)
        late = "" if r == t else "late-recorded (no run on that day; weights from today's re-simulation). "
        for a in names:
            s = st[a]
            new_dec.append({"date": fill_date(C, r).date().isoformat(), "asset": a, "weight": s["weight"], "fill_price": np.nan, "gross": np.nan, "costs": np.nan,
                            "net": np.nan, "reason": late + s["reason"], "kind": "decision", "decision_date": d.date().isoformat(), "mark_price": np.nan,
                            "gate": s["gate"], "macro_c": s["macro_c"], "macro_reason": s["macro_reason"], "run_date": rd, "code_sha": sha})
        if write_state and r == t:
            sd = out_dir / "state"
            sd.mkdir(exist_ok=True)
            p = sd / f"{d.date().isoformat()}.json"
            if not p.exists():
                p.write_text(json.dumps({"decision_bar": d.date().isoformat(), "fill_date": fill_date(C, r).date().isoformat(), "run_date": rd, "code_sha": sha,
                                         "assets": st}, indent=1, default=float))
    n_dec = append_rows(ledger_p, pd.DataFrame(new_dec), LEDGER_COLS) if new_dec else 0
    led = read_csv(ledger_p, LEDGER_COLS)

    # ---- 2. settle every stored decision whose settling bar (t+2) has closed
    D = led[led.kind == "decision"].pivot(index="decision_date", columns="asset", values="weight").reindex(columns=names).astype(float)
    D.index = pd.DatetimeIndex(D.index)
    D = D.sort_index()
    settled_keys = set(led.loc[led.kind == "settled", "decision_date"].astype(str))
    pos = {d: i for i, d in enumerate(C.index)}
    cost_parts = {}
    for a in names:
        p = D[[a]]
        cost_parts[a] = b.cm.costs(p, p.shift(1), b.sigma.reindex(D.index)[[a]], b.adv.reindex(D.index)[[a]], funding=b.f1.reindex(D.index)[[a]])
    meta = led[led.kind == "decision"].drop_duplicates("decision_date").set_index("decision_date")
    new_set = []
    for d in D.index:
        r = pos[d]
        if str(d.date()) in settled_keys or r + 2 > t:
            continue
        r1 = C.iloc[r + 2] / C.iloc[r + 1] - 1.0
        for a in names:
            w = float(D.loc[d, a])
            gross = w * (0.0 if not np.isfinite(r1[a]) else float(r1[a]))
            cst = float(cost_parts[a]["total"].loc[d])
            new_set.append({"date": C.index[r + 1].date().isoformat(), "asset": a, "weight": w, "fill_price": float(C.iloc[r + 1][a]), "gross": gross, "costs": cst,
                            "net": gross - cst, "reason": f"settled at the close of {C.index[r + 2].date()}", "kind": "settled", "decision_date": d.date().isoformat(),
                            "mark_price": float(C.iloc[r + 2][a]), "gate": "", "macro_c": np.nan, "macro_reason": "", "run_date": rd, "code_sha": sha})
    n_set = append_rows(ledger_p, pd.DataFrame(new_set), LEDGER_COLS) if new_set else 0
    led = read_csv(ledger_p, LEDGER_COLS)

    # ---- 3. closed, settled calls from the stored decisions
    n_calls = append_rows(calls_p, new_calls(led, read_csv(calls_p, CALLS_COLS), sha), CALLS_COLS)
    return {"dec": dec, "n_dec": n_dec, "n_settled": n_set, "n_calls": n_calls, "drivers": drivers, "t": t, "ledger": led, "D": D, "cost_parts": cost_parts}


def new_calls(led: pd.DataFrame, existing: pd.DataFrame, sha: str) -> pd.DataFrame:
    """A call = a run of stored decision weights with the same sign in one asset. It is appended once it has closed (weight went flat or flipped) and its last row
    has settled. P&L = sum of settled net over the rows it was held; the exit row's net (closing cost) is included when it exits to flat; on a flip the exit row
    belongs to the new call."""
    dec = led[led.kind == "decision"].drop_duplicates(["decision_date", "asset"]).sort_values("decision_date")
    stl = led[led.kind == "settled"].drop_duplicates(["decision_date", "asset"]).set_index(["asset", "decision_date"])["net"]
    seen = set(zip(existing.get("asset", []), existing.get("entry_date", [])))
    rows = []
    for a, g in dec.groupby("asset"):
        g = g.reset_index(drop=True)
        sg = np.sign(g["weight"].where(g["weight"].abs() > 1e-12, 0.0)).astype(int)
        i = 0
        while i < len(g):
            if sg[i] == 0:
                i += 1
                continue
            j = i
            while j + 1 < len(g) and sg[j + 1] == sg[i]:
                j += 1
            if j + 1 >= len(g):                       # still open
                break
            ex = j + 1                                # exit row: flat or flipped
            flat = sg[ex] == 0
            last = ex if flat else j
            key = (a, g.loc[i, "decision_date"])
            if key not in seen and all((a, g.loc[k, "decision_date"]) in stl.index for k in range(i, last + 1)):
                pnl = float(sum(stl[(a, g.loc[k, "decision_date"])] for k in range(i, last + 1)))
                gate = str(g.loc[ex, "gate"])
                if gate == "stopped":
                    er, ed = "stop", "loss > 2 sigma_20d sqrt(5)"
                elif flat:
                    er, ed = "signal", "macro gate closed" if gate == "blocked by macro" else "quant flat"
                else:
                    er, ed = "signal", "quant flip"
                rows.append({"entry_date": g.loc[i, "decision_date"], "asset": a, "side": "long" if sg[i] > 0 else "short",
                             "quant_reason": f"raw_trend_{'long' if sg[i] > 0 else 'short'}", "macro_reason": g.loc[i, "macro_reason"] if g.loc[i, "macro_c"] != 0 else f"c=0 ({g.loc[i, 'macro_reason']})",
                             "exit_date": g.loc[ex, "decision_date"], "exit_reason": er, "pnl_after_costs_frac_nav": pnl, "config": "soft", "exit_detail": ed,
                             "entry_fill_date": g.loc[i, "date"], "exit_fill_date": g.loc[ex, "date"], "entry_weight": float(g.loc[i, "weight"]), "quant_cfg": "raw",
                             "macro_cfg": "logit", "n_splits": 1, "code_sha": sha})
            i = ex
    return pd.DataFrame(rows, columns=CALLS_COLS)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="run date (default: today UTC)")
    a = ap.parse_args(argv)
    rd = pd.Timestamp(a.date) if a.date else pd.Timestamp.now("UTC").tz_localize(None).normalize()
    if rd < START_DATE:
        raise SystemExit(f"paper track starts {START_DATE.date()}")
    sha = code_sha()
    b = load_live(rd)
    res = run_core(b, DIR, rd, sha)
    from paper.v3_soft import health
    health.write(b, res, DIR, rd, sha)
    print(f"run {rd.date()} bar {b.C.index[-1].date()} sha {sha}: decisions +{res['n_dec']}, settled +{res['n_settled']}, calls +{res['n_calls']}")


if __name__ == "__main__":
    main()
