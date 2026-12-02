"""V3-data: connectors/macro_v3.py. Pure-function tests (no network): knowledge dates, event flags, lag mechanics, FOMC parsing, frozen-snapshot sanity."""
import datetime as dt

import numpy as np
import pandas as pd
import pytest

from connectors import macro_v3 as M

IDX = pd.bdate_range("2022-06-01", "2022-07-29")


def test_lag_to_index_no_lookahead():
    s = pd.Series([1.0, 2.0], index=pd.to_datetime(["2022-06-06", "2022-06-13"]))
    out = M.lag_to_index(s, 2, IDX)
    assert np.isnan(out.loc["2022-06-07"]) and np.isnan(out.loc["2022-06-07"])
    assert out.loc["2022-06-08"] == 1.0                     # Monday obs + 2 bdays = Wednesday
    assert out.loc["2022-06-14"] == 1.0 and out.loc["2022-06-15"] == 2.0


def test_asof_uses_value_only_from_its_knowledge_date():
    s = pd.Series([5.0], index=pd.to_datetime(["2022-06-10"]))
    out = M.asof_to_index(s, IDX)
    assert np.isnan(out.loc["2022-06-09"]) and out.loc["2022-06-10"] == 5.0


def test_fomc_known_dates_and_flag():
    fo = pd.DatetimeIndex(M.FOMC_FALLBACK)
    assert pd.Timestamp("2022-06-15") in fo and pd.Timestamp("2024-09-18") in fo and pd.Timestamp("2020-03-18") not in fo
    assert pd.Timestamp("2025-08-22") not in fo and pd.Timestamp("2020-03-15") not in fo
    assert len(fo[fo.year == 2019]) == 8
    flag = M.event_flag(IDX, fo)
    # held bar (close t+1 -> close t+2) must end on the decision day 2022-06-15 (Wed): decision row = Monday 2022-06-13
    assert flag.loc["2022-06-13"] == 1.0 and flag.loc["2022-06-14"] == 0.0 and flag.loc["2022-06-10"] == 0.0
    assert flag.loc["2022-07-25"] == 1.0                    # 2022-07-27 decision
    assert flag.sum() == 2


def test_event_flag_last_rows_are_zero():
    f = M.event_flag(IDX, [IDX[-1]])
    assert f.iloc[-2:].sum() == 0 and f.iloc[-3] == 1.0


def test_cot_knowledge_date_is_release_friday():
    d = M.cot_knowledge_date(pd.to_datetime(["2024-03-05"]))      # Tuesday data
    assert d[0] == pd.Timestamp("2024-03-08") and d[0].dayofweek == 4
    # Thanksgiving week: release slips to the next business day after Friday
    assert M.cot_knowledge_date(pd.to_datetime(["2024-11-26"]))[0] == pd.Timestamp("2024-12-02")
    # as-of use: nothing known on Tuesday..Thursday
    s = pd.Series([10.0], index=M.cot_knowledge_date(pd.to_datetime(["2024-03-05"])))
    out = M.asof_to_index(s, pd.bdate_range("2024-03-04", "2024-03-12"))
    assert out.loc["2024-03-07"] != out.loc["2024-03-07"] and out.loc["2024-03-08"] == 10.0


def test_finra_knowledge_date_is_after_publication():
    k = M.finra_knowledge_date(pd.to_datetime(["2026-11-13", "2026-11-30", "2026-12-31"]))
    # FINRA publication dates 2026-11-24, 2026-12-09, 2027-01-12; usable from the following business day
    assert list(k) == [pd.Timestamp("2026-11-25"), pd.Timestamp("2026-12-10"), pd.Timestamp("2027-01-13")]


def test_rolling_z_time_needs_min_obs_and_is_trailing():
    s = pd.Series(np.arange(1.0, 61.0), index=pd.date_range("2020-01-01", periods=60, freq="15D"))
    z = M.rolling_z_time(s, 730, 24)
    assert z.iloc[:23].isna().all() and z.iloc[23:].notna().all()
    s2 = s.copy()
    s2.iloc[40:] = 1e6                                   # future change must not move earlier z
    assert np.allclose(M.rolling_z_time(s2, 730, 24).iloc[:40].dropna(), z.iloc[:40].dropna())


def test_parse_fomc_handles_month_crossing_and_unscheduled():
    hist = {2018: "<h5>Jul/Aug 31-1 Meeting - 2018</h5><h5>March 2 (unscheduled) Meeting - 2018</h5><h5>June 12-13 Meeting - 2018</h5>"}
    cal = ('2019 FOMC Meetings <div class="fomc-meeting__month"><strong>January</strong></div><div class="fomc-meeting__date">29-30</div>'
           '<div class="fomc-meeting__month"><strong>March</strong></div><div class="fomc-meeting__date">19-20*</div>')
    got = M._parse_fomc(hist, cal)
    assert got == [dt.date(2018, 6, 13), dt.date(2018, 8, 1), dt.date(2019, 1, 30), dt.date(2019, 3, 20)]


@pytest.mark.skipif(not (M.RAW / "fomc_dates.csv").exists(), reason="frozen snapshot not present")
def test_frozen_fomc_snapshot_matches_fallback():
    got = pd.DatetimeIndex(pd.read_csv(M.RAW / "fomc_dates.csv", index_col=0, parse_dates=True).index)
    assert set(got) == set(pd.DatetimeIndex(M.FOMC_FALLBACK))


@pytest.mark.skipif(not (M.RAW / "finra_short_interest.csv").exists(), reason="frozen snapshot not present")
def test_frozen_finra_known_after_settlement_plus_7_bdays():
    fi = M.finra_short_interest()
    gap = np.busday_count(fi.settlement.values.astype("datetime64[D]"), fi.known.values.astype("datetime64[D]"))
    assert gap.min() >= 8 and set(fi.symbol) == set(M.FINRA_SYMBOLS)
