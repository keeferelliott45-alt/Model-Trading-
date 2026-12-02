"""D-048 task 3: options snapshot collector, offline (fixtures): schema and no overwrite."""
import pandas as pd

from connectors.collectors import options_snap as O

SNAP = pd.Timestamp("2026-12-02 07:00:00")


def test_yahoo_schema():
    rows = [{"contractSymbol": "AMD261218C00400000", "strike": 400.0, "bid": 10.1, "ask": 10.4, "lastPrice": 10.2, "impliedVolatility": 0.55, "openInterest": 123, "volume": None}]
    df = O.norm_yahoo_rows(rows, "AMD", pd.Timestamp("2026-12-18"), 427.8, SNAP, "call")
    assert list(df.columns) == O.COLS and len(df) == 1
    assert df.snapshot_utc.iloc[0] == SNAP and df.dte.iloc[0] == 16 and df.type.iloc[0] == "call"
    assert df.volume.dtype == "float64" and pd.isna(df.volume.iloc[0]) and df.iv.iloc[0] == 0.55


def test_deribit_schema_and_dvol():
    res = [{"instrument_name": "BTC-26MAR27-40000-C", "bid_price": 0.35, "ask_price": 0.36, "last": 0.37, "mark_iv": 60.2, "open_interest": 104.1, "volume": 0.0, "underlying_price": 59800.0},
           {"instrument_name": "BTC-PERPETUAL", "bid_price": 1}]                      # not an option: skipped
    df = O.norm_deribit(res, "BTC", SNAP)
    assert list(df.columns) == O.COLS and len(df) == 1
    assert df.strike.iloc[0] == 40000.0 and df.type.iloc[0] == "call" and df.expiry.iloc[0] == pd.Timestamp("2027-03-26 08:00")
    dv = O.norm_dvol([[1796000000000, 50.0, 55.0, 49.0, 52.0]], "BTC", SNAP)
    assert list(dv.columns) == ["snapshot_utc", "currency", "open", "high", "low", "close", "bar_utc"] and dv.close.iloc[0] == 52.0


def test_second_write_on_same_date_never_overwrites(tmp_path):
    df1 = pd.DataFrame({"snapshot_utc": [SNAP], "x": [1]})
    df2 = pd.DataFrame({"snapshot_utc": [SNAP + pd.Timedelta(hours=1)], "x": [2]})
    p1 = O.write_snapshot(df1, "yahoo", "AMD", tmp_path, SNAP)
    b1 = p1.read_bytes()
    p2 = O.write_snapshot(df2, "yahoo", "AMD", tmp_path, SNAP + pd.Timedelta(hours=1))
    p3 = O.write_snapshot(df2, "yahoo", "AMD", tmp_path, SNAP + pd.Timedelta(hours=1))   # even the same second
    assert len({p1, p2, p3}) == 3 and p1.name == "yahoo_AMD.parquet" and p2.name == "yahoo_AMD_080000.parquet"
    assert p1.read_bytes() == b1 and pd.read_parquet(p2).x.iloc[0] == 2
    assert p1.parent.name == "2026-12-02" and "snapshot_utc" in pd.read_parquet(p1).columns
