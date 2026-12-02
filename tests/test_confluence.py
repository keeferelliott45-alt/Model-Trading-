"""V3-H12: stack/confluence.py gate, stop rule, call bookkeeping."""
import numpy as np
import pandas as pd

from stack import confluence as X


def _setup(T=60, q=0.1, c=1.0, drift=0.0, shock=None):
    idx = pd.bdate_range("2022-01-03", periods=T)
    px = 100.0 * np.ones(T) * np.exp(drift * np.arange(T))
    if shock:
        for t, f in shock.items():
            px[t:] *= f
    C = pd.DataFrame({"A": px}, index=idx)
    Wq = pd.DataFrame({"A": np.full(T, q) if np.isscalar(q) else q}, index=idx)
    cc = pd.DataFrame({"A": np.full(T, c) if np.isscalar(c) else c}, index=idx)
    why = pd.DataFrame({"A": ["r"] * T}, index=idx, dtype=object)
    # sigma20 = 1% daily -> stop threshold 2 x 0.01 x sqrt(5) = 4.47%
    sg = pd.DataFrame({"A": np.full(T, 0.01)}, index=idx)
    return C, Wq, cc, why, sg


def test_strict_needs_agreement_soft_allows_neutral():
    C, Wq, cc, why, sg = _setup(c=0.0)
    Ws, cs = X.simulate(Wq, cc, why, C, sg, "strict")
    Wo, co = X.simulate(Wq, cc, why, C, sg, "soft")
    assert (Ws["A"] == 0).all() and len(cs) == 0
    assert (Wo["A"] == 0.1).all() and len(co) == 1 and co.exit_reason.iloc[0] == "time"
    C, Wq, cc, why, sg = _setup(c=-1.0)
    Wo, co = X.simulate(Wq, cc, why, C, sg, "soft")
    assert (Wo["A"] == 0).all()                                 # c = -sign(q) vetoes even in soft mode
    C, Wq, cc, why, sg = _setup(c=1.0)
    Ws, cs = X.simulate(Wq, cc, why, C, sg, "strict")
    assert (Ws["A"] == 0.1).all()


def test_gate_closing_exits_with_signal_reason():
    c = np.r_[np.ones(20), -np.ones(10), np.ones(30)]
    C, Wq, cc, why, sg = _setup(c=c)
    W, calls = X.simulate(Wq, cc, why, C, sg, "strict")
    assert list(calls.exit_reason) == ["signal", "time"] and calls.exit_detail.iloc[0] == "macro gate closed"
    assert calls.exit_row.iloc[0] == 20 and W["A"].iloc[20] == 0 and W["A"].iloc[19] == 0.1
    assert calls.entry_row.iloc[1] == 30                         # re-enters as soon as the gate reopens (exit was a signal, not a stop)


def test_stop_triggers_at_threshold_and_blocks_reentry_five_rows():
    # entry decision row 0, fill row 1 at 100; price falls 5% at row 10 (> 4.47%) -> stop decided at row 10, weight 0 from row 10
    C, Wq, cc, why, sg = _setup(shock={10: 0.95})
    W, calls = X.simulate(Wq, cc, why, C, sg, "soft")
    assert calls.exit_reason.iloc[0] == "stop" and calls.exit_row.iloc[0] == 10
    assert (W["A"].iloc[:10] == 0.1).all() and (W["A"].iloc[10:15] == 0).all()
    assert W["A"].iloc[15] == 0.1 and calls.entry_row.iloc[1] == 15      # 5 rows after the stop, quant sign unchanged


def test_loss_just_inside_stop_does_not_trigger_and_short_side_symmetric():
    C, Wq, cc, why, sg = _setup(shock={10: 0.96})                # -4% < 4.47%
    W, calls = X.simulate(Wq, cc, why, C, sg, "soft")
    assert len(calls) == 1 and calls.exit_reason.iloc[0] == "time"
    C, Wq, cc, why, sg = _setup(q=-0.1, c=-1.0, shock={10: 1.05})        # short loses 5%
    W, calls = X.simulate(Wq, cc, why, C, sg, "strict")
    assert calls.exit_reason.iloc[0] == "stop" and calls.side.iloc[0] == -1


def test_reentry_after_stop_when_quant_sign_flips():
    q = np.r_[np.full(12, 0.1), np.full(48, -0.1)]
    C, Wq, cc, why, sg = _setup(q=q, c=np.r_[np.ones(12), -np.ones(48)], shock={10: 0.95})
    W, calls = X.simulate(Wq, cc, why, C, sg, "strict")
    assert calls.exit_reason.iloc[0] == "stop"
    assert calls.side.iloc[1] == -1 and calls.entry_row.iloc[1] == 12    # sign flipped: block lifted before the 5 rows elapse


def test_quant_flip_reenters_same_row():
    q = np.r_[np.full(20, 0.1), np.full(40, -0.1)]
    C, Wq, cc, why, sg = _setup(q=q, c=np.r_[np.ones(20), -np.ones(40)])
    W, calls = X.simulate(Wq, cc, why, C, sg, "strict")
    assert list(calls.exit_detail)[0] == "quant flip" and calls.entry_row.iloc[1] == 20 and W["A"].iloc[20] == -0.1


def test_pnl_and_metrics():
    C, Wq, cc, why, sg = _setup(drift=0.001)
    W, calls = X.simulate(Wq, cc, why, C, sg, "soft")
    an = pd.DataFrame({"A": W["A"] * (C["A"].shift(-2) / C["A"].shift(-1) - 1.0).fillna(0.0)})
    calls = X.attach_pnl(calls, an)
    assert np.isclose(calls.pnl.iloc[0], an["A"].sum())
    m = X.call_metrics(pd.DataFrame({"pnl": [0.02, -0.01, 0.03, -0.01], "exit_reason": ["signal", "stop", "signal", "stop"]}), years=2.0)
    assert m["calls_yr"] == 2.0 and m["hit"] == 0.5 and np.isclose(m["payoff_bps"], 75.0) and np.isclose(m["payoff_ratio"], 2.5) and m["stop_rate"] == 0.5


import pytest  # noqa: E402

from connectors import macro_v3 as M  # noqa: E402


@pytest.mark.skipif(not (M.RAW / "basket_close.csv").exists(), reason="frozen snapshot not present")
def test_asset_nets_add_up_to_harness_net_on_real_panel():
    from validation import weekly_harness as WH
    H = WH.Harness()
    W, _ = X.simulate(WH.apply_book_rules(H.signal_book(pd.DataFrame(1.0, index=H.C.index, columns=H.names), rules=False)),
                      pd.DataFrame(1.0, index=H.C.index, columns=H.names), pd.DataFrame("r", index=H.C.index, columns=H.names), H.C, X.sigma20(H.C), "strict")
    an = X.asset_nets(H, W)
    assert (an.sum(axis=1).iloc[H.p0:] - H.nets(W)["base"]).abs().max() < 1e-10
