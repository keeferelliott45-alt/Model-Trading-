"""T5.7a Model Explorer: reconciliation, reasons vs votes, no future data, page contract."""
import json
import re
from pathlib import Path

import pandas as pd
import pytest

from paper.explorer import build as BD
from paper.explorer import data as DT

HAVE = Path("data/v3/raw/basket_close.csv").exists()


def test_reconcile_forward_matches_ledger_and_detects_a_mismatch():
    led = pd.DataFrame([{"kind": "settled", "asset": "A", "decision_date": f"2026-12-0{d}", "net": n} for d, n in [(1, 0.001), (2, -0.0004), (3, 0.0002)]])
    calls = pd.DataFrame([{"asset": "A", "entry_date": "2026-12-01", "exit_date": "2026-12-03", "exit_detail": "quant flat", "pnl_after_costs_frac_nav": 0.0008}])
    assert DT.reconcile_forward(calls, led) < 1e-12
    calls.loc[0, "pnl_after_costs_frac_nav"] = 0.0009
    assert DT.reconcile_forward(calls, led) > 5e-5
    calls.loc[0, ["exit_detail", "pnl_after_costs_frac_nav"]] = ["quant flip", 0.0006]     # flip: exit row belongs to the new call
    assert DT.reconcile_forward(calls, led) < 1e-12


def test_vote_text_counts_votes_pointing_with_the_position():
    v = {"1m": 1, "3m": 1, "6m": -1, "12m": None}
    assert DT.vote_text("long", v) == "Trend up on 2 of 3 lookbacks"
    assert DT.vote_text("short", v) == "Trend down on 1 of 3 lookbacks"


@pytest.mark.skipif(not (HAVE and DT.CACHE.exists()), reason="frozen data / explorer cache not present")
def test_payload_reasons_match_votes_and_no_future_data():
    P = DT.build_payload()
    asof = pd.Timestamp(P["as_of"])
    for a, s in P["state"]["assets"].items():
        m = re.search(r"on (\d) of (\d) lookbacks", s["reason"])
        if m:
            want = 1 if s["weight"] > 0 or s["quant_sign"] > 0 else -1
            votes = list(s["votes"].values())
            assert int(m.group(1)) == sum(v == want for v in votes) and int(m.group(2)) == sum(v is not None for v in votes), a
    C = DT.compute_series()["C"]
    V = DT.vote_frames(C)
    for c in P["calls"]:
        assert pd.Timestamp(c["entry"]) <= asof and (c["exit"] is None or pd.Timestamp(c["exit"]) <= asof)
        m = re.match(r"Trend (up|down) on (\d) of (\d)", c["why"])
        v = DT.votes_at(V, c["asset"], pd.Timestamp(c["entry"]))          # votes use prices <= entry date minus 5 rows only
        assert int(m.group(2)) == sum(x == (1 if c["side"] == "long" else -1) for x in v.values())
    for a, p in P["prices"].items():
        assert pd.Timestamp(p["d"][-1]) <= asof
    assert pd.Timestamp(P["curve"]["d"][-1]) <= pd.Timestamp(P["ev_last"]) + pd.Timedelta(days=5)
    assert all(pd.Timestamp(f["dec"]) <= asof for f in P["forward"])


@pytest.mark.skipif(not (HAVE and DT.CACHE.exists()), reason="frozen data / explorer cache not present")
def test_page_contract(tmp_path):
    html = BD.render(DT.build_payload())
    assert "<title>Model Explorer</title>" in html
    assert "No part of this model has passed the pre-registered validation. Research only, not a signal. Fake money only." in html
    assert 'prefers-color-scheme: dark' in html and ':root:not([data-theme="light"])' in html and ':root[data-theme="dark"]' in html
    assert "NaN" not in html.split("<script>")[1].split("</script>")[0].split("const D =")[1].split(";\nconst $")[0]
    assert len(html) < 5_000_000 and "<script src" not in html and "<link" not in html
