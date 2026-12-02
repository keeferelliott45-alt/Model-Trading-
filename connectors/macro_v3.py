"""V3 data connectors (prereg v3, D-046): GPR daily, EPU daily, FOMC / CPI / payrolls dates, CFTC COT managed money, FINRA short interest,
sector proxies. Every input is lagged to the date it was first known (no look-ahead) and put on the business-day calendar of the basket.

Snapshots are frozen under data/v3/raw/ on the first fetch and re-used afterwards, so all three V3 runs see identical inputs. Default HTTP
headers are used (no custom User-Agent). Gaps are recorded in data/v3/gaps.json and never filled from another series: a missing input
means "veto off" or context 0 downstream (NaN -> comparison False).

Knowledge-date conventions (decision at close of row t, usable only when the value was public by that close):
- GPR daily: observation date + 1 business day (same lag as connectors/sources/macro.py REGISTRY). NOT point-in-time (disclosed in the report).
- EPU daily (FRED USEPUINDXD): observation date + 2 business days (REGISTRY lag).
- VIXCLS, DFII10, DX-Y.NYB: observation date + 1 business day (connectors/layerab.LAGS).
- COT: report date (Tuesday) + 3 days = the Friday release (3:30 pm ET), usable at the close of that Friday; a federal holiday between the
  Tuesday and the Friday moves the release to the next business day after the Friday.
- FINRA short interest: publication = 7 business days after the settlement date (FINRA schedule), usable from the NEXT business day's close.
- FOMC / CPI / payrolls dates are calendars published in advance; flags are attached to the decision row whose held bar (close t+1 -> close t+2)
  ends on the event day.
"""
from __future__ import annotations

import datetime as dt
import io
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from connectors import layerab as L
from connectors.sources import macro

ROOT = Path(__file__).resolve().parents[1]
V3 = ROOT / "data" / "v3"
RAW = V3 / "raw"
START = "2016-01-01"

LAG_GPR, LAG_EPU, LAG_VIX, LAG_DFII, LAG_DXY, LAG_FUND = 1, 2, 1, 1, 1, 1
FINRA_PUB_BDAYS = 7  # FINRA short-interest publication: 7 business days after the settlement date (finra.org reporting-dates page)
FINRA_SYMBOLS = ("AMD", "AVGO", "CEG", "CRWV", "IREN")
COT_CODES = {"GLD": "088691", "SLV": "084691"}  # CFTC contract market codes: GOLD / SILVER - COMMODITY EXCHANGE INC. (futures only, disaggregated)
RELEASE_IDS = {"cpi": 10, "payrolls": 50}  # ALFRED release ids: Consumer Price Index (CPIAUCSL), Employment Situation (PAYEMS)
SOURCES = {
    "gpr": "https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent.xls",
    "epu": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=USEPUINDXD",
    "fomc": "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm (+ fomchistorical2016..2020.htm)",
    "cpi": "https://alfred.stlouisfed.org/release/downloaddates?rid=10&ff=txt",
    "payrolls": "https://alfred.stlouisfed.org/release/downloaddates?rid=50&ff=txt",
    "cot": "https://publicreporting.cftc.gov/resource/72hh-3qpy.json",
    "finra": "https://api.finra.org/data/group/otcMarket/name/consolidatedShortInterest",
}

# Scheduled FOMC decision days (second day of each scheduled meeting), scraped 2026-12-02 from the URLs in SOURCES["fomc"]. Used only if the
# scrape fails. Unscheduled (2020-03-03, 2020-03-15) and cancelled (2020-03-18) meetings are excluded: they were not known in advance.
# 2025-08-22 is listed on the Fed calendar page but is not a rate-setting meeting (Jackson Hole / framework statement), so it is excluded.
FOMC_FALLBACK = (
    "2016-01-27 2016-03-16 2016-04-27 2016-06-15 2016-07-27 2016-09-21 2016-11-02 2016-12-14 2017-02-01 2017-03-15 2017-05-03 2017-06-14 "
    "2017-07-26 2017-09-20 2017-11-01 2017-12-13 2018-01-31 2018-03-21 2018-05-02 2018-06-13 2018-08-01 2018-09-26 2018-11-08 2018-12-19 "
    "2019-01-30 2019-03-20 2019-05-01 2019-06-19 2019-07-31 2019-09-18 2019-10-30 2019-12-11 2020-01-29 2020-04-29 2020-06-10 2020-07-29 "
    "2020-09-16 2020-11-05 2020-12-16 2021-01-27 2021-03-17 2021-04-28 2021-06-16 2021-07-28 2021-09-22 2021-11-03 2021-12-15 2022-01-26 "
    "2022-03-16 2022-05-04 2022-06-15 2022-07-27 2022-09-21 2022-11-02 2022-12-14 2023-02-01 2023-03-22 2023-05-03 2023-06-14 2023-07-26 "
    "2023-09-20 2023-11-01 2023-12-13 2024-01-31 2024-03-20 2024-05-01 2024-06-12 2024-07-31 2024-09-18 2024-11-07 2024-12-18 2025-01-29 "
    "2025-03-19 2025-05-07 2025-06-18 2025-07-30 2025-09-17 2025-10-29 2025-12-10 2026-01-28 2026-03-18 2026-04-29 2026-06-17 2026-07-29 "
    "2026-09-16 2026-10-28 2026-12-09"
).split()
FOMC_EXCLUDE = {dt.date(2025, 8, 22)}

_GAPS: dict[str, dict] = {}


# ------------------------------------------------------------------------------------------------ snapshots + gap log
def _snap(name: str, fn) -> pd.DataFrame:
    """Frozen snapshot: fetch once into data/v3/raw/<name>.csv and re-use."""
    RAW.mkdir(parents=True, exist_ok=True)
    p = RAW / f"{name}.csv"
    if p.exists():
        return pd.read_csv(p, index_col=0, parse_dates=True)
    df = fn()
    df.to_csv(p)
    return df


def _gap(source: str, requested: str, obtained: str, note: str = ""):
    _GAPS[source] = {"requested": requested, "obtained": obtained, "note": note}


def _range(idx) -> str:
    idx = pd.DatetimeIndex(idx)
    return "none" if len(idx) == 0 else f"{idx.min().date()}..{idx.max().date()} ({len(idx)} obs)"


def save_gaps():
    """Merge this process' gap log into data/v3/gaps.json (macro_inputs and veto_inputs may run in different processes)."""
    V3.mkdir(parents=True, exist_ok=True)
    merged = load_gaps()
    merged.update(_GAPS)
    (V3 / "gaps.json").write_text(json.dumps(merged, indent=1))


def load_gaps() -> dict:
    p = V3 / "gaps.json"
    return json.loads(p.read_text()) if p.exists() else {}


# ------------------------------------------------------------------------------------------------ pure helpers (unit-tested)
def lag_to_index(s: pd.Series, lag_bdays: int, index: pd.DatetimeIndex) -> pd.Series:
    """Value known at the close of each row: observation date + `lag_bdays` business days, forward-filled. Same mechanics as layerab.lagged_to_calendar."""
    return L.lagged_to_calendar(s, lag_bdays, index)


def asof_to_index(s: pd.Series, index: pd.DatetimeIndex) -> pd.Series:
    """`s` is already indexed by the date it became known (usable at that date's close): forward-fill onto `index`."""
    s = s.dropna()
    s = s[~s.index.duplicated(keep="last")].sort_index()
    return s.reindex(s.index.union(index)).ffill().reindex(index)


def _fed_holidays(start, end) -> pd.DatetimeIndex:
    from pandas.tseries.holiday import USFederalHolidayCalendar
    return USFederalHolidayCalendar().holidays(start=start, end=end)


def cot_knowledge_date(report_dates) -> pd.DatetimeIndex:
    """COT knowledge date = the Friday release (report Tuesday + 3 days). If a federal holiday falls in (Tuesday, Friday] the release slips to the
    next business day after that Friday. Holidays are US federal (CFTC follows them)."""
    rd = pd.DatetimeIndex(report_dates)
    out = rd + pd.Timedelta(days=3)
    if len(rd) == 0:
        return out
    hol = _fed_holidays(rd.min(), rd.max() + pd.Timedelta(days=10))
    out = out.to_numpy().copy()
    for i, d0 in enumerate(rd):
        fri = d0 + pd.Timedelta(days=3)
        if any((h > d0) and (h <= fri) for h in hol):
            out[i] = (fri + pd.offsets.CustomBusinessDay(1, holidays=hol)).to_datetime64()
    return pd.DatetimeIndex(out)


def finra_knowledge_date(settlement_dates) -> pd.DatetimeIndex:
    """Publication = settlement + 7 US business days (FINRA schedule); usable from the NEXT business day's close (publication time of day is not stated)."""
    sd = pd.DatetimeIndex(settlement_dates)
    if len(sd) == 0:
        return sd
    hol = _fed_holidays(sd.min(), sd.max() + pd.Timedelta(days=40))
    bd = pd.offsets.CustomBusinessDay(holidays=hol)
    return pd.DatetimeIndex([d + (FINRA_PUB_BDAYS + 1) * bd for d in sd])


def event_flag(index: pd.DatetimeIndex, event_dates, lead: int = 2) -> pd.Series:
    """1.0 on decision row t when the held bar (close t+1 -> close t+2) ends on an event day, i.e. index[t+lead] is an event date. Calendars are
    published in advance, so this uses no unknown information. Last `lead` rows are 0."""
    ev = set(pd.DatetimeIndex(event_dates).normalize())
    arr = np.zeros(len(index))
    for i in range(len(index) - lead):
        if index[i + lead] in ev:
            arr[i] = 1.0
    return pd.Series(arr, index=index)


def rolling_z_time(s: pd.Series, days: int, min_obs: int) -> pd.Series:
    """z-score of each observation against the trailing `days` calendar days (including itself) of a sparse series; NaN until `min_obs` observations."""
    s = s.dropna()
    w = s.rolling(f"{days}D", min_periods=min_obs)
    m, sd = w.mean(), w.std()
    return ((s - m) / sd.replace(0, np.nan))


def rolling_z_obs(s: pd.Series, n: int, min_obs: int) -> pd.Series:
    s = s.dropna()
    m, sd = s.rolling(n, min_periods=min_obs).mean(), s.rolling(n, min_periods=min_obs).std()
    return (s - m) / sd.replace(0, np.nan)


# ------------------------------------------------------------------------------------------------ fetchers
def gpr_daily() -> pd.Series:
    def f():
        df = pd.read_excel(io.BytesIO(requests.get(SOURCES["gpr"], timeout=120).content))
        df["date"] = pd.to_datetime(df["date"].astype(str), errors="coerce")
        return df.dropna(subset=["date"]).set_index("date")[["GPRD"]]
    s = _snap("gpr_daily", f)["GPRD"].astype(float)
    _gap("GPR daily", f"{START}..today", _range(s.index[s.index >= START]), "file re-estimated by the authors; not point-in-time")
    return s


def epu_daily() -> pd.Series:
    def f():
        df = pd.read_csv(io.StringIO(requests.get(SOURCES["epu"], timeout=120).text))
        return pd.DataFrame({"EPU": pd.to_numeric(df.iloc[:, 1], errors="coerce").values}, index=pd.to_datetime(df.iloc[:, 0]))
    s = _snap("epu_daily", f)["EPU"].dropna().astype(float)
    _gap("EPU daily (FRED USEPUINDXD)", f"{START}..today", _range(s.index[s.index >= START]), "FRED vintage not archived by us; latest values used")
    return s


def _parse_fomc(hist_pages: dict[int, str], cal: str) -> list[dt.date]:
    months = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                                          "November", "December"], 1)}
    mnum = lambda s: months.get(s.strip()) or {k[:3]: v for k, v in months.items()}[s.strip()[:3]]  # noqa: E731
    out: list[dt.date] = []
    for y, t in hist_pages.items():
        for h in re.findall(r"<h5[^>]*>([^<]*(?:Meeting|Conference)[^<]*)</h5>", t):
            if "unscheduled" in h.lower() or "cancel" in h.lower():
                continue
            m = re.match(r"\s*([A-Za-z/]+)\s+(\d+)(?:-(\d+))?\s+Meeting - (\d{4})", h)
            if m:
                mon, d1, d2, yy = m.groups()
                out.append(dt.date(int(yy), mnum(mon.split("/")[-1]), int(d2 or d1)))
    for sec in re.split(r"(?=\d{4} FOMC Meetings)", cal)[1:]:
        y = int(sec[:4])
        for mo, da in re.findall(r"fomc-meeting__month[^>]*><strong>([^<]*)</strong>.*?fomc-meeting__date[^>]*>([^<]*)<", sec, re.S):
            da = da.strip().rstrip("*").strip()
            m = re.match(r"(\d+)(?:-(\d+))?", da)
            if m and "unscheduled" not in da.lower():
                d1, d2 = m.groups()
                out.append(dt.date(y, mnum(mo.split("/")[-1]), int(d2 or d1)))
    return sorted({d for d in out if d not in FOMC_EXCLUDE})


def fomc_dates() -> pd.DatetimeIndex:
    """Scheduled FOMC decision days 2016..: scraped from federalreserve.gov; falls back to the hard-coded FOMC_FALLBACK (source URL above)."""
    def f():
        try:
            hist = {y: requests.get(f"https://www.federalreserve.gov/monetarypolicy/fomchistorical{y}.htm", timeout=60).text for y in range(2016, 2021)}
            cal = requests.get("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm", timeout=60).text
            d = [x for x in _parse_fomc(hist, cal) if x <= dt.date(2026, 12, 31)]
            note = "scraped"
            if len(d) < 80:
                raise RuntimeError(f"only {len(d)} dates parsed")
        except Exception as e:  # noqa: BLE001
            d, note = [pd.Timestamp(x).date() for x in FOMC_FALLBACK], f"scrape failed ({str(e)[:60]}); hard-coded list"
        return pd.DataFrame({"date": pd.to_datetime(d), "src": note}).set_index("date")
    df = _snap("fomc_dates", f)
    _gap("FOMC decision dates", f"{START}..2026-12", _range(df.index), str(df["src"].iloc[0]) + "; scheduled meetings only")
    return pd.DatetimeIndex(df.index)


def release_dates(kind: str) -> pd.DatetimeIndex:
    """ALFRED release dates (dates when the release was published/revised) for CPI (rid 10, CPIAUCSL) or Employment Situation (rid 50, PAYEMS)."""
    def f():
        t = requests.get(f"https://alfred.stlouisfed.org/release/downloaddates?rid={RELEASE_IDS[kind]}&ff=txt", timeout=60).text
        d = re.findall(r"^(\d{4}-\d{2}-\d{2})$", t.split("Release Dates:")[1], re.M)
        return pd.DataFrame({"date": pd.to_datetime(d)}).set_index("date").assign(x=1)
    df = _snap(f"release_dates_{kind}", f)
    idx = pd.DatetimeIndex(df.index[df.index >= START])
    _gap(f"{kind.upper()} release dates (ALFRED rid {RELEASE_IDS[kind]})", f"{START}..today", _range(idx), "release-level dates (any series of the release revised)")
    return idx


def cot_net(market: str) -> pd.Series:
    """Managed-money net long (long - short contracts), disaggregated futures-only, indexed by the KNOWLEDGE date (Friday release). market in {GLD, SLV}."""
    def f():
        rows, off = [], 0
        while True:
            r = requests.get(SOURCES["cot"], params={"$where": f"cftc_contract_market_code='{COT_CODES[market]}'", "$limit": 5000, "$offset": off,
                                                     "$order": "report_date_as_yyyy_mm_dd"}, timeout=120).json()
            rows += r
            if len(r) < 5000:
                break
            off += 5000
        df = pd.DataFrame(rows)
        d = pd.to_datetime(df["report_date_as_yyyy_mm_dd"])
        net = pd.to_numeric(df["m_money_positions_long_all"]) - pd.to_numeric(df["m_money_positions_short_all"])
        return pd.DataFrame({"net": net.values}, index=d).sort_index()
    df = _snap(f"cot_net_{market}", f)
    s = df["net"].astype(float)
    _gap(f"CFTC COT managed money net ({'gold' if market == 'GLD' else 'silver'})", f"{START}..today (156-wk z needs a warm-up)", _range(s.index),
         "full 2006+ history fetched; observations before 2016 serve only as z-score warm-up")
    return pd.Series(s.values, index=cot_knowledge_date(s.index)).groupby(level=0).last()


def finra_short_interest() -> pd.DataFrame:
    """Rows: symbol, settlement, days_to_cover, short_position, adv, known (knowledge date)."""
    def f():
        body = {"limit": 5000, "compareFilters": [{"compareType": "GREATER", "fieldName": "settlementDate", "fieldValue": "2015-12-31"}],
                "domainFilters": [{"fieldName": "symbolCode", "values": list(FINRA_SYMBOLS)}]}
        r = requests.post(SOURCES["finra"], json=body, headers={"Accept": "application/json"}, timeout=180)
        r.raise_for_status()
        df = pd.DataFrame(r.json())
        df = df.rename(columns={"symbolCode": "symbol", "settlementDate": "settlement", "daysToCoverQuantity": "days_to_cover",
                                "currentShortPositionQuantity": "short_position", "averageDailyVolumeQuantity": "adv"})
        return df[["symbol", "settlement", "days_to_cover", "short_position", "adv"]].set_index("settlement")
    df = _snap("finra_short_interest", f).reset_index()
    df["settlement"] = pd.to_datetime(df["settlement"])
    df["known"] = finra_knowledge_date(df["settlement"])
    for s in FINRA_SYMBOLS:
        x = df[df.symbol == s]
        _gap(f"FINRA short interest {s}", f"{START}..today", _range(x.settlement), "archive starts 2017-12-29; listing date limits CEG/IREN/CRWV; revisions not tracked")
    return df.sort_values(["symbol", "settlement"]).reset_index(drop=True)


def sector_proxies() -> pd.DataFrame:
    """Daily closes of SMH and XLU on the business-day calendar (layerab.yf_panel), frozen in data/v3/raw/."""
    def f():
        C, _ = L.basket_panel(["SMH", "XLU"])
        return C
    C = _snap("sector_proxies", f)
    for s in ("SMH", "XLU"):
        _gap(f"{s} (sector proxy)", f"{START}..today", _range(C[s].dropna().index))
    return C


def basket_prices(names=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Frozen (close, usd volume) of the v2 basket, so H10/H11/H12 and the benchmarks all see the same panel."""
    names = list(names or L.BASKET_V2)
    cache = {}

    def f():
        if not cache:
            cache["C"], cache["V"] = L.basket_panel(names)
        return cache

    C = _snap("basket_close", lambda: f()["C"])
    V = _snap("basket_vol", lambda: f()["V"])
    return C[names], V[names]


def funding_7d(name: str) -> pd.Series:
    """Trailing 7-calendar-day sum of daily funding paid by a long (Hyperliquid where available, else Deribit), indexed by observation day."""
    def f():
        return L.funding_daily(name).to_frame("f")
    s = _snap(f"funding_{name}", f)["f"].astype(float)
    full = s.reindex(pd.date_range(s.index.min(), s.index.max(), freq="D"))
    out = full.rolling(7, min_periods=7).sum()
    _gap(f"funding {name} (7d)", f"{START}..today", _range(s.index))
    return out.dropna()


# ------------------------------------------------------------------------------------------------ assembled inputs
def macro_inputs(index: pd.DatetimeIndex) -> pd.DataFrame:
    """H10 inputs on `index`, each lagged to its knowledge date: vix_z, epu_z, gpr_z (252d z), dfii_chg20, dxy_chg60, ev_fomc, ev_cpi, ev_nfp."""
    from regime.inputs import zscore
    vix = _snap("vixcls", lambda: macro.fred("VIXCLS").to_frame("v"))["v"]
    dfii = _snap("dfii10", lambda: macro.fred("DFII10").to_frame("v"))["v"]
    dxy = _snap("dxy", lambda: macro.yf_close("DX-Y.NYB").to_frame("v"))["v"]
    for n, s in (("VIX (FRED VIXCLS)", vix), ("DFII10", dfii), ("DXY (DX-Y.NYB)", dxy)):
        _gap(n, f"{START}..today", _range(s.dropna().index[s.dropna().index >= START]))
    out = pd.DataFrame(index=index)
    out["vix_z"] = zscore(lag_to_index(vix, LAG_VIX, index), 252)
    out["epu_z"] = zscore(lag_to_index(epu_daily(), LAG_EPU, index), 252)
    out["gpr_z"] = zscore(lag_to_index(gpr_daily(), LAG_GPR, index), 252)
    d = lag_to_index(dfii, LAG_DFII, index)
    out["dfii_chg20"] = d - d.shift(20)
    x = lag_to_index(dxy, LAG_DXY, index)
    out["dxy_chg60"] = np.log(x / x.shift(60))
    out["ev_fomc"] = event_flag(index, fomc_dates())
    out["ev_cpi"] = event_flag(index, release_dates("cpi"))
    out["ev_nfp"] = event_flag(index, release_dates("payrolls"))
    for a in ("vix_z", "epu_z", "gpr_z", "dfii_chg20", "dxy_chg60"):
        fv = out[a].first_valid_index()
        _gap(f"context input {a} (usable from)", f"{index.min().date()}..{index.max().date()}",
             "never" if fv is None else f"{fv.date()}..{out[a].last_valid_index().date()} ({int(out[a].notna().sum())} rows)", "NaN -> rule clause False / context 0")
    save_gaps()
    return out


def veto_inputs(index: pd.DatetimeIndex) -> pd.DataFrame:
    """H11 positioning z-scores on `index` (columns = basket names that have an input; others are absent -> veto off).
    GLD/SLV: COT managed-money net long z over 156 weekly obs (min 104). Equities: FINRA days-to-cover z over 2 years (min 24 obs).
    BTC/ETH: 7-day funding z over 252 days."""
    from regime.inputs import zscore
    out = pd.DataFrame(index=index)
    for a in ("GLD", "SLV"):
        s = cot_net(a)
        z = rolling_z_obs(s, 156, 104)
        out[a] = asof_to_index(z, index)
    fi = finra_short_interest()
    for sym in FINRA_SYMBOLS:
        x = fi[fi.symbol == sym].set_index("known")["days_to_cover"].astype(float)
        x = x[~x.index.duplicated(keep="last")].sort_index()
        out[sym] = asof_to_index(rolling_z_time(x, 730, 24), index)
    for a in ("BTC", "ETH"):
        out[a] = zscore(lag_to_index(funding_7d(a), LAG_FUND, index), 252)
    for a in out.columns:
        fv = out[a].first_valid_index()
        _gap(f"veto z-score {a} (usable from)", f"{index.min().date()}..{index.max().date()}",
             "never" if fv is None else f"{fv.date()}..{out[a].last_valid_index().date()} ({int(out[a].notna().sum())} rows)",
             "veto is OFF before the first usable row")
    save_gaps()
    return out
