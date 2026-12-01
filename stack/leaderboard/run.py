"""V2-H9 leaderboard engine: build weights per CPCV split per contestant (checkpointed), run them through the harness cost model, aggregate.

Evaluation index: rows from the first date with >= 2 available assets up to the last row with a complete t+3 window. CPCV (N=10, k=2, 45 splits,
label horizon 31 calendar days = 21 business days + 1 fill bar, embargo 30 days) is cut on that index. Split Sharpes use the split's test rows of the net
series produced by weights fitted on that split's train rows only. The contestant's OOS daily series = mean over the 9 splits in which each day is a test
day (each day is in exactly 9 of the 45 test sets).
"""
from __future__ import annotations

import pickle
import time
from pathlib import Path

import numpy as np
import pandas as pd

from connectors import layerab as L
from stack.leaderboard import contestants as K
from trend import layer_b as B
from validation.costs import CostModel
from validation.cpcv import cpcv_splits
from validation.stress import run_book

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "v2_h9"
BORROW = {"CRWV": 0.03, "IREN": 0.03, "default": 0.005}  # D-038
HORIZON = pd.Timedelta(days=31)
EMBARGO = pd.Timedelta(days=30)
ORDER = ["trend", "reversal", "kelly", "lgbm", "mlp", "gru"]
VARIANTS = ("base", "costs_x2", "delay1")


class Engine:
    def __init__(self, names=None):
        names = list(names or L.BASKET_V2)
        C, V = L.basket_panel(names)
        self.names = names
        self.C, self.V = C, V
        self.ctx = K.make_ctx(C)
        _, self.sigma, self.adv, self.f1, self.f2 = L.cost_context(C, V, names)
        venue = {n: ("hyperliquid" if n in L.HL else "other") for n in names}
        self.cm = CostModel(venue, capital=L.CAPITAL, borrow_annual=BORROW, periods_per_year=L.PPY)
        self.R1, self.R2 = L.period_returns(C, 1), L.period_returns(C, 2)
        N = len(C)
        self.keep = C.index[:-3]
        navail = self.ctx.avail.sum(axis=1)
        self.p0 = int(np.argmax(navail >= 2))
        self.ev = C.index[self.p0:N - 3]
        self.splits = cpcv_splits(self.ev, label_horizon=HORIZON, embargo=EMBARGO)
        self._cache: dict = {}

    # -- harness
    def nets(self, Wm: pd.DataFrame) -> dict[str, pd.Series]:
        key = pd.util.hash_pandas_object(Wm, index=True).sum(), Wm.shape
        if key in self._cache:
            return self._cache[key]
        W = K.daily_from_monthly(Wm, self.C.index).reindex(columns=self.names).fillna(0.0).reindex(self.keep)
        kw = dict(cost_model=self.cm, sigma_daily=self.sigma.reindex(self.keep), adv_usd=self.adv.reindex(self.keep), delay=0)
        out = {
            "base": run_book(W, self.R1.reindex(self.keep), funding=self.f1.reindex(self.keep), **kw)["net"],
            "costs_x2": run_book(W, self.R1.reindex(self.keep), funding=self.f1.reindex(self.keep), cost_multiplier=2.0, **kw)["net"],
            "delay1": run_book(W, self.R2.reindex(self.keep), funding=self.f2.reindex(self.keep), **kw)["net"],
        }
        out = {k: v.iloc[self.p0:] for k, v in out.items()}
        if len(self._cache) > 200:
            self._cache.clear()
        self._cache[key] = out
        return out

    # -- weights per split (checkpointed)
    def split_weights(self, name: str) -> list[pd.DataFrame]:
        OUT.mkdir(parents=True, exist_ok=True)
        ck = OUT / f"{name}_W.pkl"
        if ck.exists():
            return pickle.loads(ck.read_bytes())
        t0 = time.time()
        ctx, p0 = self.ctx, self.p0
        out: list[pd.DataFrame] = []
        if name in ("trend", "reversal"):
            Wm = K.trend_monthly(ctx) if name == "trend" else K.reversal_monthly(ctx)
            out = [Wm] * len(self.splits)
        elif name == "kelly":
            paths = {ks: K.kelly_path(ctx, *ks) for ks in K.KELLY_GRID}
            sh = {ks: self.nets(w)["base"] for ks, w in paths.items()}
            chosen = []
            for s in self.splits:
                best, bs = None, -np.inf
                for ks in K.KELLY_GRID:
                    v = sh[ks].to_numpy(float)[s.train_idx]
                    v = v[~np.isnan(v)]
                    sr = v.mean() / v.std(ddof=1) if len(v) > 1 and v.std(ddof=1) > 0 else -np.inf
                    if sr > bs:
                        best, bs = ks, sr
                chosen.append(best)
                out.append(paths[best])
            self.kelly_choice = {str(ks): chosen.count(ks) for ks in K.KELLY_GRID}
            print("kelly chosen (k,s) counts over 45 splits:", self.kelly_choice, flush=True)
        else:
            fn = {"lgbm": K.lgbm_predict, "mlp": K.mlp_predict, "gru": K.gru_predict}[name]
            for i, s in enumerate(self.splits):
                tr, te = p0 + s.train_idx, p0 + s.test_idx
                out.append(fn(ctx, tr) if name != "gru" else fn(ctx, tr, te))
                print(f"  {name} split {i + 1}/45 t={time.time() - t0:.0f}s", flush=True)
        ck.write_bytes(pickle.dumps(out))
        print(f"{name}: weights built in {time.time() - t0:.0f}s", flush=True)
        return out

    # -- evaluation of one contestant
    def evaluate(self, name: str) -> dict:
        Ws = self.split_weights(name)
        n = len(self.ev)
        agg = {v: np.zeros(n) for v in VARIANTS}
        cnt = np.zeros(n)
        sharpes = {v: [] for v in VARIANTS}
        for s, Wm in zip(self.splits, Ws):
            nn = self.nets(Wm)
            cnt[s.test_idx] += 1
            for v in VARIANTS:
                x = nn[v].to_numpy(float)
                agg[v][s.test_idx] += np.nan_to_num(x[s.test_idx])
                t = x[s.test_idx]
                t = t[~np.isnan(t)]
                sd = t.std(ddof=1) if len(t) > 1 else np.nan
                sharpes[v].append(float(t.mean() / sd * np.sqrt(L.PPY)) if sd and sd > 0 else 0.0)  # D-031: flat split = Sharpe 0
        series = {v: pd.Series(agg[v] / np.where(cnt > 0, cnt, np.nan), index=self.ev) for v in VARIANTS}
        return {"name": name, "sharpes": {v: np.array(x) for v, x in sharpes.items()}, "series": series, "weights": Ws}

    def earn_index(self) -> pd.DatetimeIndex:
        """Dates on which the net return of decision row t is actually earned (close t+1 -> close t+2)."""
        return self.C.index[self.p0 + 2:self.p0 + 2 + len(self.ev)]

    def benchmark_net(self, kind: str) -> pd.Series:
        return self.nets(K.benchmark_monthly(self.ctx, kind))["base"]
