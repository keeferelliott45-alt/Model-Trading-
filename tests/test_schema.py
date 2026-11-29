import datetime
import numpy as np
import pandas as pd
import pytest

from stack.schema import COLUMNS, SignalSchemaError, validate_signals


def good():
    return pd.DataFrame({
        "timestamp": pd.to_datetime(["2024-01-01 01:00", "2024-01-01 01:00"], utc=True),
        "asset": ["BTC", "ETH"],
        "signal": [0.5, -0.5],
        "confidence": [1.0, 0.4],
    })


def test_valid_frame_accepted_and_ordered():
    df = good()[["confidence", "signal", "asset", "timestamp"]]
    df["meta_note"] = ["a", "b"]
    out = validate_signals(df, "T")
    assert tuple(out.columns) == COLUMNS + ("meta_note",)


def test_missing_column():
    with pytest.raises(SignalSchemaError, match="missing"):
        validate_signals(good().drop(columns="confidence"), "T")


def test_unprefixed_extra_column():
    df = good()
    df["foo"] = 1
    with pytest.raises(SignalSchemaError, match="meta_"):
        validate_signals(df, "T")


def test_timestamp_naive():
    df = good()
    df["timestamp"] = df["timestamp"].dt.tz_localize(None)
    with pytest.raises(SignalSchemaError, match="timestamp"):
        validate_signals(df, "T")


def test_timestamp_not_utc():
    df = good()
    df["timestamp"] = df["timestamp"].dt.tz_convert(datetime.timezone(datetime.timedelta(hours=2)))
    with pytest.raises(SignalSchemaError, match="UTC"):
        validate_signals(df, "T")


def test_timestamp_nat():
    df = good()
    df.loc[0, "timestamp"] = pd.NaT
    with pytest.raises(SignalSchemaError, match="NaT"):
        validate_signals(df, "T")


def test_asset_not_str():
    df = good()
    df["asset"] = [1, 2]
    with pytest.raises(SignalSchemaError, match="asset"):
        validate_signals(df, "T")


def test_asset_empty_or_nan():
    df = good()
    df.loc[0, "asset"] = ""
    with pytest.raises(SignalSchemaError, match="asset"):
        validate_signals(df, "T")
    df = good()
    df.loc[0, "asset"] = np.nan
    with pytest.raises(SignalSchemaError, match="asset"):
        validate_signals(df, "T")


@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
def test_signal_nonfinite(bad):
    df = good()
    df.loc[0, "signal"] = bad
    with pytest.raises(SignalSchemaError, match="signal"):
        validate_signals(df, "T")


def test_confidence_nan():
    df = good()
    df.loc[0, "confidence"] = np.nan
    with pytest.raises(SignalSchemaError, match="confidence"):
        validate_signals(df, "T")


@pytest.mark.parametrize("bad", [-0.01, 1.01])
def test_confidence_out_of_range(bad):
    df = good()
    df.loc[0, "confidence"] = bad
    with pytest.raises(SignalSchemaError, match="confidence"):
        validate_signals(df, "T")


def test_duplicates():
    df = good()
    df.loc[1, "asset"] = "BTC"
    with pytest.raises(SignalSchemaError, match="duplicate"):
        validate_signals(df, "T")


def test_empty():
    with pytest.raises(SignalSchemaError, match="empty"):
        validate_signals(good().iloc[0:0], "T")
