"""Shared harness for the V3 hypotheses (H10, H11, H12): weekly/daily decision weights on the v2 basket -> CPCV split nets -> table statistics.

Same conventions as stack/leaderboard/run.py (H9): decision at close t, fill at close t+1, earned return R1[t] = C[t+2]/C[t+1]-1; costs D-012/D-014/D-022
with borrow {CRWV 3%, IREN 3%, default 0.5%}; stress = costs x2 and +1 day; CPCV N=10, k=2 (45 splits) with an 8 calendar-day label horizon and a
30-day embargo (weekly books); periods_per_year = 252. A configuration's OOS series = mean over the 9 splits in which each day is a test day.

Book rules applied to every V3 book (prereg v3): D-041 short cap (each short at most 5% of the row's gross; the basket names are all >= 180 days old
by the 252-row rule and are always in the top-20, so only the cap bites) and D-040 (each side's gross <= 0.5, scaled down proportionally).
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

from connectors import layerab as L
from connectors import macro_v3 as M
from factors.short_filter import filter_shorts
from stack.leaderboard import contestants as K
from trend import layer_b as B
from validation.costs import CostModel
from validation.cpcv import cpcv_splits
from validation.dsr import deflated_sharpe
from validation.stress import run_book

BORROW = {"CRWV": 0.03, "IREN": 0.03, "default": 0.005}
HORIZON = pd.Timedelta(days=8)
EMBARGO = pd.Timedelta(days=30)
VARIANTS = ("base", "costs_x2", "delay1")
TGT_VOL = 0.10
HEADER = "**Research only. No component has passed validation (D-037).**"


def apply_book_rules(W: pd.DataFrame, side_cap: float = 0.5, short_cap: float = 0.05) -> pd.DataFrame:
    """D-041 (each short <= short_cap x row gross, nothing redistributed) then D-040 (each side's gross scaled to <= side_cap)."""
    allowed = pd.DataFrame(True, index=W.index, columns=W.columns)
    X = filter_shorts(W, allowed, cap=short_cap)
    lg = X.clip(lower=0).sum(axis=1)
    sg = (-X.clip(upper=0)).sum(axis=1)
    sl = np.where(lg > side_cap, side_cap / lg.replace(0, np.nan), 1.0)
    ss = np.where(sg > side_cap, side_cap / sg.replace(0, np.nan), 1.0)
    sl, ss = np.nan_to_num(sl, nan=1.0), np.nan_to_num(ss, nan=1.0)
    out = X.clip(lower=0).mul(sl, axis=0) + X.clip(upper=0).mul(ss, axis=0)
    return out


def max_dd(net: pd.Series) -> float:
    eq = (1.0 + net.dropna()).cumprod().to_numpy()
    return float((eq / np.maximum.accumulate(np.r_[1.0, eq])[1:] - 1.0).min())


def sharpe(x: pd.Series) -> float:
    x = x.dropna()
    return float(x.mean() / x.std(ddof=1) * np.sqrt(L.PPY)) if len(x) > 1 and x.std(ddof=1) > 0 else 0.0


def alpha_corr(net: pd.Series, bench: pd.Series) -> tuple[float, float, float]:
    """(corr, beta, annualised alpha) of daily `net` on the equal-weight basket's daily net, OLS with intercept."""
    d = pd.concat([net, bench], axis=1).dropna()
    if len(d) < 30:
        return np.nan, np.nan, np.nan
    y, x = d.iloc[:, 0].to_numpy(), d.iloc[:, 1].to_numpy()
    beta, a = np.polyfit(x, y, 1)
    return float(np.corrcoef(x, y)[0, 1]), float(beta), float(a * L.PPY)


class Harness:
    def __init__(self, names=None):
        names = list(names or L.BASKET_V2)
        C, V = M.basket_prices(names)
        self.names, self.C, self.V = names, C, V
        self.ctx = K.make_ctx(C)                       # only for the evaluation start (>= 2 assets available) and the EW benchmark
        _, self.sigma, self.adv, self.f1, self.f2 = L.cost_context(C, V, names)
        venue = {n: ("hyperliquid" if n in L.HL else "other") for n in names}
        self.cm = CostModel(venue, capital=L.CAPITAL, borrow_annual=BORROW, periods_per_year=L.PPY)
        self.R1, self.R2 = L.period_returns(C, 1), L.period_returns(C, 2)
        N = len(C)
        self.keep = C.index[:-3]
        self.p0 = int(np.argmax(self.ctx.avail.sum(axis=1) >= 2))
        self.ev = C.index[self.p0:N - 3]
        self.splits = cpcv_splits(self.ev, label_horizon=HORIZON, embargo=EMBARGO)
        self.vol = B.ewma_vol(C)
        self.sig = B.trend_signal(C)
        self.avail = self.sig.notna() & self.vol.gt(0)  # Layer B availability (>= 252 + 5 rows of history, no backfill)
        self._cache: dict = {}

    # -------------------------------------------------------------------------------- books
    def signal_book(self, S: pd.DataFrame, tgt: float = TGT_VOL, rules: bool = True) -> pd.DataFrame:
        """Weekly book: weight = S x tgt / vol / N_available, decided at the last row of each week, held until the next. No hysteresis."""
        S = S.reindex(index=self.C.index, columns=self.names).fillna(0.0)
        ok = self.avail
        n = ok.sum(axis=1).replace(0, np.nan)
        T = (S * tgt / self.vol).where(ok).div(n, axis=0).fillna(0.0)
        start = ok.any(axis=1).idxmax()
        dates = B.week_ends(self.C.index)
        dates = dates[dates >= start]
        W = T.loc[dates].reindex(self.C.index).ffill().fillna(0.0)
        W.loc[W.index < dates[0]] = 0.0
        return apply_book_rules(W) if rules else W

    # -------------------------------------------------------------------------------- nets
    def nets(self, W: pd.DataFrame) -> dict[str, pd.Series]:
        W = W.reindex(columns=self.names).fillna(0.0)
        key = pd.util.hash_pandas_object(W, index=True).sum(), W.shape
        if key in self._cache:
            return self._cache[key]
        Wk = W.reindex(self.keep)
        kw = dict(cost_model=self.cm, sigma_daily=self.sigma.reindex(self.keep), adv_usd=self.adv.reindex(self.keep), delay=0)
        out = {
            "base": run_book(Wk, self.R1.reindex(self.keep), funding=self.f1.reindex(self.keep), **kw)["net"],
            "costs_x2": run_book(Wk, self.R1.reindex(self.keep), funding=self.f1.reindex(self.keep), cost_multiplier=2.0, **kw)["net"],
            "delay1": run_book(Wk, self.R2.reindex(self.keep), funding=self.f2.reindex(self.keep), **kw)["net"],
        }
        out = {k: v.iloc[self.p0:] for k, v in out.items()}
        if len(self._cache) > 400:
            self._cache.clear()
        self._cache[key] = out
        return out

    def split_sharpe(self, x: pd.Series | np.ndarray, idx: np.ndarray) -> float:
        v = np.asarray(x, float)[idx]
        v = v[~np.isnan(v)]
        sd = v.std(ddof=1) if len(v) > 1 else np.nan
        return float(v.mean() / sd * np.sqrt(L.PPY)) if sd and sd > 0 else 0.0  # D-031: flat split = Sharpe 0

    def evaluate(self, W) -> dict:
        """W: one daily decision-weight frame (same for every split) or a list of 45 frames (one per split, fitted on its train rows only)."""
        Ws = [W] * len(self.splits) if isinstance(W, pd.DataFrame) else list(W)
        n = len(self.ev)
        agg = {v: np.zeros(n) for v in VARIANTS}
        cnt = np.zeros(n)
        sh = {v: [] for v in VARIANTS}
        for s, Wi in zip(self.splits, Ws):
            nn = self.nets(Wi)
            cnt[s.test_idx] += 1
            for v in VARIANTS:
                x = nn[v].to_numpy(float)
                agg[v][s.test_idx] += np.nan_to_num(x[s.test_idx])
                sh[v].append(self.split_sharpe(x, s.test_idx))
        series = {v: pd.Series(agg[v] / np.where(cnt > 0, cnt, np.nan), index=self.ev) for v in VARIANTS}
        return {"sharpes": {v: np.array(x) for v, x in sh.items()}, "series": series}

    def train_sharpe(self, W: pd.DataFrame, split) -> float:
        """Annualised Sharpe of the base net on a split's TRAIN rows (used for in-split config choice, H12)."""
        return self.split_sharpe(self.nets(W)["base"], split.train_idx)

    # -------------------------------------------------------------------------------- benchmarks
    def benchmark_weights(self) -> dict[str, pd.DataFrame]:
        import pickle
        from pathlib import Path
        out = {"equal-weight basket (monthly rebalanced)": K.daily_from_monthly(K.benchmark_monthly(self.ctx, "ew"), self.C.index),
               "60/40 BTC/GLD (monthly rebalanced)": K.daily_from_monthly(K.benchmark_monthly(self.ctx, "6040"), self.C.index)}
        p = Path(__file__).resolve().parents[1] / "data" / "v2_h9" / "trend_W.pkl"
        h9 = pickle.loads(p.read_bytes())[0]
        w9 = K.daily_from_monthly(h9, self.C.index).reindex(columns=self.names).fillna(0.0)
        out["H9 trend (monthly, as pickled, uncapped shorts)"] = w9
        out["H9 trend (monthly) with D-040/D-041 book rules"] = apply_book_rules(w9)
        return out

    def ew_net(self) -> pd.Series:
        return self.nets(K.daily_from_monthly(K.benchmark_monthly(self.ctx, "ew"), self.C.index))["base"]

    def btc_gld(self) -> tuple[pd.Series, pd.Series]:
        btc = L.period_returns(self.C[["BTC"]], 1)["BTC"].reindex(self.ev)
        gld = L.period_returns(self.C[["GLD"]], 1)["GLD"].reindex(self.ev).fillna(0.0)
        return btc, gld

    def earn_index(self) -> pd.DatetimeIndex:
        return self.C.index[self.p0 + 2:self.p0 + 2 + len(self.ev)]


def stats_row(res: dict, ew_net: pd.Series, n_trials: int | None = None) -> dict:
    """Table statistics for one configuration (or benchmark when n_trials is None)."""
    sh = res["sharpes"]
    net = res["series"]["base"].dropna()
    corr, beta, alpha = alpha_corr(res["series"]["base"], ew_net)
    row = {"med": float(np.median(sh["base"])), "npos": int((sh["base"] > 0).sum()), "med2": float(np.median(sh["costs_x2"])),
           "med3": float(np.median(sh["delay1"])), "mdd": max_dd(net) * 100, "ann": float(net.mean() * L.PPY * 100), "sr": sharpe(net),
           "corr": corr, "beta": beta, "alpha": alpha * 100, "net": net}
    if n_trials is not None:
        row["dsr"] = deflated_sharpe(net, n_trials, periods_per_year=L.PPY)["dsr"]
    return row


def rules_1_5(row: dict, pbo_value: float) -> dict[str, bool]:
    """v1 section 4 rules 1-5 (per-config; PBO is the hypothesis-level value)."""
    return {"rule1 median>0": row["med"] > 0, "rule2 >=27/45": row["npos"] >= 27, "rule3 PBO<0.5": pbo_value < 0.5,
            "rule4 costs x2 >0": row["med2"] > 0, "rule5 +1 day >0": row["med3"] > 0}


def table_lines(rows: dict[str, dict], pbo_value: float | None, extra_cols: list[tuple[str, str, str]] | None = None) -> list[str]:
    """Markdown table: median split Sharpe, splits positive /45, costs x2, +1 day, max DD %, mean annual return %, DSR, PBO, corr, alpha (+ extras)."""
    extra_cols = extra_cols or []
    head = ["config", "median split Sharpe", "splits positive /45", "costs x2 median", "+1 day median", "max drawdown %", "mean annual return %", "DSR",
            "PBO", "corr to EW basket", "beta-adj alpha %/yr"] + [c[0] for c in extra_cols]
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for name, r in rows.items():
        dsr = f"{r['dsr']:.4f}" if "dsr" in r else "n/a"
        pb = f"{pbo_value:.3f}" if ("dsr" in r and pbo_value is not None) else "n/a"
        cells = [name, f"{r['med']:.3f}", f"{r['npos']}", f"{r['med2']:.3f}", f"{r['med3']:.3f}", f"{r['mdd']:.1f}", f"{r['ann']:.2f}", dsr, pb,
                 f"{r['corr']:.2f}", f"{r['alpha']:.2f}"]
        for _, key, fmt in extra_cols:
            v = r.get(key, np.nan)
            cells.append(fmt % v if v == v else "n/a")
        out.append("| " + " | ".join(cells) + " |")
    return out


def now() -> float:
    return time.time()


TRIAL_LOG = None


def append_trial(trial_id: str, family: str, data: str, n_configs: int, best: str, verdict: str, report: str, log=None) -> bool:
    """Append ONE row to '## New trials' of prereg/TRIAL_LOG.md (idempotent on the id). Must be called before the report is written."""
    import datetime as dt
    from pathlib import Path
    log = Path(log or Path(__file__).resolve().parents[1] / "prereg" / "TRIAL_LOG.md")
    lines = log.read_text().splitlines(keepends=True)
    if any(l.startswith(f"| {trial_id} |") for l in lines):
        return False
    s0 = next(i for i, l in enumerate(lines) if l.strip().lower().startswith("## new trials"))
    last = s0
    for i in range(s0 + 1, len(lines)):
        if lines[i].startswith("|"):
            last = i
        elif lines[i].strip() and last > s0:
            break
    lines.insert(last + 1, f"| {trial_id} | {dt.date.today().isoformat()} | {family} | {data} | {n_configs} | {best} | {verdict} | {report} |\n")
    log.write_text("".join(lines))
    return True


def gaps_table() -> list[str]:
    g = M.load_gaps()
    out = ["| source | requested range | obtained range | note |", "|---|---|---|---|"]
    out += [f"| {k} | {v['requested']} | {v['obtained']} | {v['note']} |" for k, v in g.items()]
    return out


def n_through(trial_id: str, log=None) -> int:
    """DSR trial count N as of the row `trial_id` (1,199 + every logged configuration up to and including that row), so a re-run reproduces the original N."""
    import tempfile
    from pathlib import Path
    from validation.dsr import trial_count
    log = Path(log or Path(__file__).resolve().parents[1] / "prereg" / "TRIAL_LOG.md")
    lines = log.read_text().splitlines(keepends=True)
    k = next(i for i, l in enumerate(lines) if l.startswith(f"| {trial_id} |"))
    keep = [l for i, l in enumerate(lines) if i <= k or not l.startswith("|")]
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
        f.write("".join(keep))
    return trial_count(f.name)
