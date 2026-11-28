"""The interactive notebooks' data guard (notebooks/interactive/devdata.py). No licensed data needed.

Run: pytest tests/test_interactive_holdout.py
"""
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
NB = ROOT / "notebooks" / "interactive"
sys.path.insert(0, str(NB))
import devdata as dd  # noqa: E402
import holdout  # noqa: E402  (devdata puts code/ on the path)


def test_boundary_is_the_repositorys():
    assert dd.START == pd.Timestamp(holdout.HOLDOUT_START) == pd.Timestamp("2020-01-01")
    assert dd.DEV_END == pd.Timestamp("2019-12-31")


@pytest.mark.parametrize("end", ["2020-01-01", "2020-01-31", "2026-06-30"])
def test_requests_into_the_holdout_raise(end):
    with pytest.raises(dd.HoldoutError):
        dd.check_end(end)
    for loader in (dd.load_panel, dd.members_fn, dd.load_market, dd.load_fedfunds, dd.load_daily_volume,
                   dd.load_grid_panel):
        with pytest.raises(dd.HoldoutError):
            loader(end=end)


def test_assert_dev():
    dd.assert_dev(pd.date_range("2003-01-31", "2019-12-31", freq="ME"))
    with pytest.raises(dd.HoldoutError):
        dd.assert_dev(pd.date_range("2019-11-30", "2020-01-31", freq="ME"))


@pytest.mark.parametrize("name", ["cen_replication/a3_holdout.csv", "cen_replication/a2_holdout.csv",
                                  "cen_replication/a2_holdout_cost_robustness.csv", "news_text/drift_holdout.csv"])
def test_holdout_files_are_refused(name):
    with pytest.raises(dd.HoldoutError):
        dd.committed(name)


def test_committed_series_are_cut_to_development():
    w = dd.committed("verified/waterfall_monthly_traded.csv", date_col="Date")
    assert w.Date.max() < dd.START and w.Date.min() < pd.Timestamp("2004-01-01")


def test_no_data_switch(monkeypatch):
    monkeypatch.setenv("SGX_NOTEBOOK_NO_DATA", "1")
    assert dd.have_data() is False


def test_notebooks_read_data_only_through_the_guard():
    for f in NB.glob("0*.py"):
        code = f.read_text()
        assert not re.search(r"final\s*=\s*True", code), f.name  # never the hold-out branch of resmom_compare
        assert "read_csv" not in code and "read_parquet" not in code, f.name  # all reads go through devdata
        assert "import timing" not in code, f.name  # the A3-cost engine is never loaded
