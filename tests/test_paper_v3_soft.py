"""T5.8b: V3-H12 soft paper track (paper/v3_soft): idempotence, append-only ledgers, live == backtest functions on a historical date."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from paper.v3_soft import health as HL
from paper.v3_soft import model as MD
from paper.v3_soft import run as R
from regime import macro_context as MC
from stack import confluence as X
from trend import layer_b as B
from trend import quant_v3 as Q
from validation import weekly_harness as WH
from validation.costs import CostModel

NAMES = ["BTC", "ETH", "AMD", "GLD"]
T = 1000


def synth(T=T, seed=5):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2020-01-01", periods=T)
    drift = np.where(np.sin(np.arange(T) / 60.0) > 0, 0.0012, -0.0008)[:, None]
    r = rng.normal(0.0, 0.015, (T, len(NAMES))) + drift
    C = pd.DataFrame(100 * np.exp(np.cumsum(r, axis=0)), index=idx, columns=NAMES)
    fwd = (C.shift(-6) / C.shift(-1) - 1).mean(axis=1).fillna(0.0)          # planted link so the logit has something to say
    inp = pd.DataFrame({f: rng.normal(size=T) for f in MC.FEATS}, index=idx)
    inp["vix_z"] = -fwd.to_numpy() * 40 + rng.normal(size=T)
    inp[["ev_fomc", "ev_cpi", "ev_nfp"]] = 0.0
    Z = pd.DataFrame(0.0, index=idx, columns=NAMES)
    vol = C.pct_change().ewm(span=60, min_periods=40).std() * np.sqrt(252)
    avail = B.trend_signal(C).notna() & vol.gt(0)
    return C, avail, inp, Z


def bundle(C, avail, inp, Z):
    venue = {n: ("hyperliquid" if n in ("BTC", "ETH") else "other") for n in C.columns}
    cm = CostModel(venue, capital=100_000, borrow_annual={"default": 0.005}, periods_per_year=252)
    sigma = C.pct_change().rolling(30, min_periods=20).std()
    adv = pd.DataFrame(1e9, index=C.index, columns=C.columns)
    f1 = pd.DataFrame(0.0, index=C.index, columns=C.columns)
    p0 = int(np.argmax(avail.sum(axis=1).to_numpy() >= 2))
    return R.Bundle(C, avail, p0, inp, Z, cm, sigma, adv, f1, [])


def cut(d, n):
    C, avail, inp, Z = d
    return C.iloc[:n], avail.iloc[:n], inp.iloc[:n], Z.iloc[:n]


def test_live_equals_backtest_functions_on_a_historical_date():
    C, avail, inp, Z = synth()
    n = 700                                                                   # decision row = 699, find a Wednesday
    while C.index[n - 1].weekday() != 2:
        n -= 1
    d = n - 1
    Cd, ad, idn, Zd = cut((C, avail, inp, Z), n)
    live = MD.decide(Cd, ad, idn, Zd, np.arange(0, n))
    # backtest functions on the full data, logit trained on the rows whose 5-day label was complete at d
    vl, vs = Q.veto_flags(Z, list(C.columns))
    Wq = WH.apply_book_rules(Q.quant_weights(C, C, vl, vs)[0])
    c, why, _ = MC.logit_context(inp, C, avail, np.arange(0, d - 5))
    Wb, _ = X.simulate(Wq, c, why, C, X.sigma20(C), "soft", qlabel="raw")
    assert np.abs(live["W"].iloc[d].to_numpy() - Wb.iloc[d].to_numpy()).max() < 1e-9
    assert np.abs(live["Wq"].iloc[d].to_numpy() - Wq.iloc[d].to_numpy()).max() < 1e-9
    assert np.abs(live["W"].to_numpy()[-30:] - Wb.to_numpy()[d - 29:d + 1]).max() < 1e-9   # the whole recent path agrees too
    assert np.abs(Wq.to_numpy()).sum() > 0 and np.abs(Wb.to_numpy()).sum() > 0


def test_idempotent_and_never_rewrites_past_rows(tmp_path):
    d = synth()
    start = d[0].index[800]
    out = tmp_path / "p"
    b1 = bundle(*cut(d, 806))
    r1 = R.run_core(b1, out, b1.C.index[-1] + pd.Timedelta(days=1), "sha1", decision_start=start, write_state=True)
    led1 = (out / "ledger.csv").read_bytes()
    assert r1["n_dec"] == 6 * len(NAMES) and (out / "ledger.csv").exists()
    # same data again: nothing appended
    r1b = R.run_core(b1, out, b1.C.index[-1] + pd.Timedelta(days=1), "sha1", decision_start=start)
    assert r1b["n_dec"] == 0 and r1b["n_settled"] == 0 and (out / "ledger.csv").read_bytes() == led1
    # two bars later: the old bytes are an exact prefix, new rows are appended (decisions + settlements of the bars whose t+2 closed)
    b2 = bundle(*cut(d, 808))
    R.run_core(b2, out, b2.C.index[-1] + pd.Timedelta(days=1), "sha2", decision_start=start)
    led2 = (out / "ledger.csv").read_bytes()
    assert led2.startswith(led1) and len(led2) > len(led1)
    L = pd.read_csv(out / "ledger.csv")
    assert not L.duplicated(["kind", "decision_date", "asset"]).any()
    assert (L.kind == "settled").sum() == len(NAMES) * (808 - 800 - 2)
    # settled row = decision weight x next-bar return - costs, by hand for one asset
    s = L[(L.kind == "settled") & (L.asset == "AMD")].iloc[0]
    r = d[0].index.get_loc(pd.Timestamp(s.decision_date))
    C = d[0]
    assert abs(s.gross - s.weight * (C["AMD"].iloc[r + 2] / C["AMD"].iloc[r + 1] - 1)) < 1e-12 and abs(s.net - (s.gross - s.costs)) < 1e-15
    assert abs(s.fill_price - C["AMD"].iloc[r + 1]) < 1e-9
    assert L.loc[L.kind == "decision", "code_sha"].tolist()[:6 * len(NAMES)] == ["sha1"] * 6 * len(NAMES)   # rows keep the sha of the run that wrote them
    # a third run on the same data as the second is again a no-op
    R.run_core(b2, out, b2.C.index[-1] + pd.Timedelta(days=1), "sha3", decision_start=start)
    assert (out / "ledger.csv").read_bytes() == led2


def test_health_checks_pass_on_synthetic_run(tmp_path):
    d = synth()
    b = bundle(*cut(d, 812))
    res = R.run_core(b, tmp_path, b.C.index[-1] + pd.Timedelta(days=1), "shaX", decision_start=d[0].index[800])
    cks = HL.checks(b, res)
    assert [n for n, ok, _ in cks if not ok] == []
    assert HL.write(b, res, tmp_path, b.C.index[-1] + pd.Timedelta(days=1), "shaX")
    assert "PASS" in (tmp_path / "health.md").read_text()


def test_calls_are_appended_once_and_reconcile_with_the_ledger(tmp_path):
    d = synth()
    b = bundle(*cut(d, 960))
    R.run_core(b, tmp_path, b.C.index[-1], "s", decision_start=d[0].index[700])
    cp = tmp_path / "calls.csv"
    calls = pd.read_csv(cp)
    assert list(calls.columns)[:16] == R.CALLS_COLS[:16]
    led = pd.read_csv(tmp_path / "ledger.csv")
    stl = led[led.kind == "settled"].set_index(["asset", "decision_date"])["net"]
    assert len(calls) > 0
    for r in calls.itertuples():
        last = r.exit_date if r.exit_detail != "quant flip" else None            # a flip's exit row belongs to the new call
        rows = [k for k in stl.index if k[0] == r.asset and r.entry_date <= k[1] and (k[1] <= r.exit_date if last else k[1] < r.exit_date)]
        assert rows and abs(sum(stl[k] for k in rows) - r.pnl_after_costs_frac_nav) < 1e-9
    assert set(calls.exit_reason) <= {"signal", "stop"}
    before = cp.read_bytes()
    R.run_core(b, tmp_path, b.C.index[-1], "s2", decision_start=d[0].index[700])
    assert cp.read_bytes() == before


@pytest.mark.skipif(not Path("data/v3/raw/basket_close.csv").exists(), reason="frozen V3 snapshots not present (data/ is gitignored)")
def test_frozen_data_live_equals_backtest_on_a_historical_date():
    from connectors import macro_v3 as M
    H = WH.Harness()
    inp_f, Z_f = M.macro_inputs(H.C.index), M.veto_inputs(H.C.index)
    n = int(np.flatnonzero(H.C.index == pd.Timestamp("2026-06-24"))[0]) + 1    # a Wednesday
    d = n - 1
    Cd = H.C.iloc[:n]
    live = MD.decide(Cd, H.avail.iloc[:n], MD.macro_inputs_live(Cd.index, M), M.veto_inputs(Cd.index), np.arange(H.p0, n))
    vl, vs = Q.veto_flags(Z_f, H.names)
    Wq = WH.apply_book_rules(Q.quant_weights(H.C, H.C, vl, vs)[0])
    c, why, _ = MC.logit_context(inp_f, H.C, H.avail, np.arange(H.p0, d - 5))
    Wb, _ = X.simulate(Wq, c, why, H.C, X.sigma20(H.C), "soft", qlabel="raw")
    assert np.abs(live["W"].iloc[d].to_numpy() - Wb.iloc[d].to_numpy()).max() < 1e-9
    assert np.abs(live["W"].to_numpy()[-60:] - Wb.to_numpy()[d - 59:d + 1]).max() < 1e-9
