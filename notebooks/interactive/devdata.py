"""Development-period data access for the interactive notebooks. The only way they read data.

Every loader here returns rows dated before HOLDOUT_START (2020-01-01, from code/holdout.py) and
raises HoldoutError if a caller asks for anything on or after it. Monthly returns are indexed by
holding month, so the last formation month (2019-12) has no next-month return: that return would
be January 2020, inside the hold-out.

Raw licensed panels are read from DATA_DIR (default ~/datasets, as config.py). Nothing read here is
written back to the repository. Without the data, `have_data()` is False and the notebooks show
committed aggregates from results/ instead.

Hold-out boundaries in this repository (see notebooks/interactive/README.md):
- resmom, A2, A3-cost, news layer: holding months from 2020-01 (code/holdout.py, PREREG files).
- 65-test specification grid: development 1995-01 to 2019-12; its 2020+ hold-out is untouched.
- Kalman extension: 2019-12-01 onward (results/kalman/PREREG.md). Not loaded by these notebooks.
"""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
RESULTS = REPO / "results"
for p in (REPO, REPO / "code", REPO / "code" / "cen"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from holdout import HOLDOUT_START  # noqa: E402  the repository's single boundary

START = pd.Timestamp(HOLDOUT_START)
DEV_END = START - pd.Timedelta(days=1)  # 2019-12-31

# Committed files the notebooks must never read.
# a3_holdout.csv: A3-cost hold-out, queued and not run; it must stay unseen.
# The A2 and news hold-out files hold 2020+ returns of signals A3-cost re-uses; reading them
# would put hold-out information in front of anyone exploring here.
BLOCKED = {"a3_holdout.csv", "a2_holdout.csv", "a2_holdout_cost_robustness.csv",
           "a2_holdout_size_terciles.csv", "drift_holdout.csv", "drift_holdout_placebo.csv"}
# The one hold-out result shown, once, as a disclosed confirmatory table (results/resmom/PREREG.md).
CONFIRMATORY = {"resmom/comparison_final.csv"}

DATA_DIR = Path(os.environ.get("DATA_DIR", Path.home() / "datasets"))
DERIVED = DATA_DIR / "derived" / "sgx_equities"
PANEL = DERIVED / "derived_sgx_broad_panel_m_1991_2026.csv"
INDEX = DATA_DIR / "wrds" / "world_indices" / "wrds_compustat_world_index_constituents_a_1990_2026.csv"
DAILY = DATA_DIR / "wrds" / "sgx_equities" / "wrds_compustat_sg_secdaily_d_1984_2026.csv"
NEEDED = [PANEL, INDEX, DAILY, DERIVED / "derived_sgx_daily_rets_d_2000_2026.parquet",
          DERIVED / "derived_sgx_cs_spreads_traded_m_1993_2026.csv",
          DATA_DIR / "wrds" / "sgx_equities" / "wrds_markit_sg_secfinance_d_2002_2026.csv"]


class HoldoutError(RuntimeError):
    """A request touched the hold-out period or a blocked hold-out file."""


def check_end(end):
    """Refuse any request that reaches the hold-out."""
    end = pd.Timestamp(end)
    if end >= START:
        raise HoldoutError(f"requested data to {end.date()}; the hold-out starts {START.date()}")
    return end


def assert_dev(dates, what="data"):
    """Raise if any date is on or after the hold-out start."""
    d = pd.to_datetime(pd.Series(dates)).dropna()
    if len(d) and d.max() >= START:
        raise HoldoutError(f"{what} contains {d.max().date()}, on or after {START.date()}")


def have_data():
    """True when the licensed panels are on this machine (and the opt-out is not set)."""
    if os.environ.get("SGX_NOTEBOOK_NO_DATA"):
        return False
    try:
        import config  # noqa: F401  local, git-excluded; code/cen/_paths.py needs it
    except BaseException:  # config.py stops with SystemExit when DATA_DIR is missing
        return False
    return all(f.exists() for f in NEEDED)


def committed(rel, date_col=None):
    """A committed results file. Blocked hold-out files raise; dated rows are cut to development."""
    if Path(rel).name in BLOCKED:
        raise HoldoutError(f"{rel} is a hold-out file and is not read here")
    if "holdout" in rel and rel not in CONFIRMATORY:
        raise HoldoutError(f"{rel} is a hold-out file and is not read here")
    df = pd.read_csv(RESULTS / rel)
    if date_col:
        df[date_col] = pd.to_datetime(df[date_col])
        df = df[df[date_col] < START]
        assert_dev(df[date_col], rel)
    return df


def confirmatory_resmom():
    """The residual momentum hold-out table, already scored once (commit 9e86f96). Display only."""
    return pd.read_csv(RESULTS / "resmom" / "comparison_final.csv")


def members_fn(end=DEV_END):
    """Point-in-time index members at a date: the latest June WRDS snapshot (canonical_rerun.py)."""
    check_end(end)
    wc = pd.read_csv(INDEX, parse_dates=["JuneDate"])
    wc = wc[wc.JuneDate <= end]
    wc["SecID"] = wc.gvkey.astype(str) + "_" + wc.iid.astype(str)
    snaps = sorted(wc.JuneDate.unique())
    sets = {s: set(g.SecID) for s, g in wc.groupby("JuneDate")}

    def members(d):
        v = [s for s in snaps if s <= d]
        return sets[v[-1]] if v else None
    return members


def load_panel(start="1995-01-01", end=DEV_END):
    """Monthly broad panel, development rows only, with point-in-time membership, turnover and the
    next month's return joined on the calendar inside the development window."""
    end = check_end(end)
    cols = ["Date", "SecID", "conm", "gsector", "PX_ADJ", "MKT_CAP", "PX_VOLUME", "Return_1M",
            "MOM_12_1", "LogMktCap", "Amihud"]
    p = pd.read_csv(PANEL, usecols=cols, parse_dates=["Date"], low_memory=False)
    p = p[p.Date <= end]  # cut at read: the panel's own Fwd column is not loaded (it crosses 2020)
    nxt = p[["SecID", "Date", "Return_1M"]].rename(columns={"Return_1M": "Fwd"})
    nxt["Date"] = nxt.Date - pd.offsets.MonthEnd(1)
    p = p.merge(nxt, on=["SecID", "Date"], how="left")
    p = p[p.Date >= pd.Timestamp(start) - pd.offsets.MonthEnd(1)]
    members = members_fn(end)
    p["member"] = [s in (members(d) or ()) for s, d in zip(p.SecID, p.Date)]
    # Turnover: the month's traded value (sum of daily unadjusted close x shares traded, Compustat Security
    # Daily) over market cap. Not PX_VOLUME x PX_ADJ: PX_VOLUME is the last day's share volume only and
    # PX_ADJ divides by today's adjustment factor, which carries later splits and bonus issues
    # (docs/turnover_discrepancy.md).
    v = load_daily_volume(end)[["SecID", "Date", "dv_sum"]]
    p = p.merge(v, on=["SecID", "Date"], how="left")
    p["Turnover"] = p.dv_sum / (p.MKT_CAP * 1e6)
    assert_dev(p.Date, "panel")
    return p.reset_index(drop=True)


def load_daily_volume(end=DEV_END):
    """Monthly volume aggregates from Compustat Security Daily, development rows only (cut at read).
    vol_sum: shares traded in the month; vol_last: shares traded on the last trading day;
    dv_mean, dv_sum: mean and sum of daily traded value prccd * cshtrd (unadjusted, SGD);
    prc_last: last unadjusted close. One row per SecID (gvkey_iid, as the broad panel) and month."""
    end = check_end(end)
    cols = ["gvkey", "iid", "datadate", "prccd", "cshtrd"]
    parts = []  # aggregated per chunk to keep memory small; a month split across chunks is merged below
    for c in pd.read_csv(DAILY, usecols=cols, chunksize=1_000_000, dtype={"gvkey": str, "iid": str,
                         "prccd": "float64", "cshtrd": "float64"}, parse_dates=["datadate"]):
        c = c[c.datadate <= end]
        if c.empty:
            continue
        c["dv"] = c.prccd * c.cshtrd
        c["SecID"] = c.gvkey.str.lstrip("0") + "_" + c.iid
        c["Date"] = c.datadate + pd.offsets.MonthEnd(0)
        c = c.sort_values("datadate")
        g = c.groupby(["SecID", "Date"])
        parts.append(pd.DataFrame({"vol_sum": g.cshtrd.sum(min_count=1), "dv_sum": g.dv.sum(min_count=1),
                                   "dv_n": g.dv.count(), "last_day": g.datadate.max(),
                                   "vol_last": g.cshtrd.last(), "prc_last": g.prccd.last()}))
    a = pd.concat(parts).reset_index().sort_values("last_day")
    g = a.groupby(["SecID", "Date"])
    out = pd.DataFrame({"vol_sum": g.vol_sum.sum(min_count=1), "dv_sum": g.dv_sum.sum(min_count=1),
                        "dv_n": g.dv_n.sum(), "vol_last": g.vol_last.last(), "prc_last": g.prc_last.last()})
    out["dv_mean"] = out.dv_sum / out.dv_n.where(out.dv_n > 0)
    out = out.drop(columns="dv_n").reset_index()
    assert_dev(out.Date, "daily volume")
    return out


def load_grid_panel(end=DEV_END):
    """The 65-test grid's own monthly panel (`sgp_panel_monthly.csv`, original project folder, not in
    DATA_DIR), if SGX_GRID_PANEL points at it; else None. Rows cut at read; the forward return of the
    last development month (January 2020) is blanked."""
    end = check_end(end)
    path = os.environ.get("SGX_GRID_PANEL")
    if not path or not Path(path).exists():
        return None
    g = pd.read_csv(path, usecols=["gvkey", "Date", "InIndex", "MOM_12_1", "MOM_6_1", "BM", "DY", "ROE",
                                     "LogMktCap", "Turnover", "Amihud", "Fwd_Ret_1M"], parse_dates=["Date"])
    g = g[g.Date <= end].copy()
    g.loc[g.Date + pd.offsets.MonthEnd(1) >= START, "Fwd_Ret_1M"] = np.nan
    assert_dev(g.Date, "grid panel")
    return g


def load_market(end=DEV_END):
    """Monthly equal-weight market return of the daily panel (`mkt_ew`), development months only."""
    end = check_end(end)
    d = pd.read_parquet(DERIVED / "derived_sgx_daily_rets_d_2000_2026.parquet", columns=["datadate", "mkt_ew"])
    d = d[d.datadate <= end].drop_duplicates("datadate").set_index("datadate").mkt_ew.sort_index()
    m = (1 + d.fillna(0)).resample("ME").prod() - 1
    assert_dev(m.index, "market")
    return m


def load_fedfunds(end=DEV_END):
    """US effective fed funds rate, monthly (FRED FEDFUNDS, a public series kept in DATA_DIR)."""
    end = check_end(end)
    f = pd.read_csv(DATA_DIR / "fred" / "us_macro" / "fred_fedfunds_m_1954_2026.csv")
    f.columns = ["Date", "ff"]
    f["Date"] = pd.to_datetime(f.Date) + pd.offsets.MonthEnd(0)
    f = f[f.Date <= end].set_index("Date").ff.astype(float)
    assert_dev(f.index, "fed funds")
    return f


def resmom_dev_forms():
    """Formations of the residual momentum study, development only (resmom_compare.load(final=False))."""
    import resmom_compare as rc
    rets, member, p = rc.load(final=False)
    assert_dev(rets.index, "daily returns")
    assert_dev(p.Date, "monthly panel")
    return rc, rc.formations(rets, member, p)


def scale_costs(forms, m):
    """The same formations with every Corwin-Schultz half-spread multiplied by m (fees unchanged)."""
    return {d: (e.assign(cs_half_bp_l=e.cs_half_bp_l * m), w, hs * m) for d, (e, w, hs) in forms.items()}


def dev_book(rc, forms, signal, scheme):
    """One development book from resmom_compare.book, cut to holding months before the hold-out."""
    r = rc.holdout.reported(rc.book(forms, signal, scheme), False)
    assert_dev(r.index, "book")
    return r


def nw_t(x, lags=6):
    """Newey-West t of the mean; the formula of nw_t in code/cen/extend.py, which cannot be
    imported without ta and the local config.py."""
    import statsmodels.api as sm
    y = np.asarray(pd.Series(x).dropna())
    return float(sm.OLS(y, np.ones(len(y))).fit(cov_type="HAC", cov_kwds={"maxlags": lags}).tvalues[0])


def sharpe(x, ppy=12):
    x = pd.Series(x).dropna()
    return float(x.mean() / x.std() * np.sqrt(ppy)) if len(x) > 2 else np.nan


def max_dd(x):
    c = (1 + pd.Series(x).dropna()).cumprod()
    return float(((c - c.cummax()) / c.cummax()).min())
