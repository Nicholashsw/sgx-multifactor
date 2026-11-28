# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "marimo>=0.26",
#     "numpy",
#     "pandas",
#     "scipy",
#     "statsmodels",
#     "altair",
#     "pyarrow",
#     "ta==0.11.0",
# ]
# ///
"""Robustness across sub-periods and market regimes inside the development window, plus the one
disclosed confirmatory result (the residual momentum hold-out, already scored once). Run:
    marimo edit notebooks/interactive/03_robustness_regimes.py
"""
import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="SGX robustness and regimes")


@app.cell
def _():
    import sys
    from pathlib import Path

    import altair as alt
    import marimo as mo
    import numpy as np
    import pandas as pd
    from scipy import stats

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import devdata as dd

    HAVE = dd.have_data()
    return HAVE, alt, dd, mo, np, pd, stats


@app.cell
def _(HAVE, dd, mo):
    mo.md(f"""
# Robustness and regimes

- Sections 1 to 3 are **EXPLORATORY**: development months only (to 2019-12), may be varied, generate hypotheses.
- Section 4 is **CONFIRMATORY**: the residual momentum hold-out, pre-registered and scored once on 19 Nov 2026
  (commits 9e86f96 and 4346920). It is shown as recorded and is not explored.

The hold-out starts {dd.START.date()}. COVID 2020 and everything after it lie inside the hold-out, so no
COVID regime can be studied here. The A3-cost hold-out is queued and not run; nothing here reads it.

Data mode: **{"local licensed panels (DATA_DIR)" if HAVE else "no licensed data: committed aggregates only"}**.
""")
    return


@app.cell
def _(dd, mo, np, stats):
    # README check 1: "65-test specification grid: 24 clear t=1.96, one clears t=3.0, zero survive BHY"
    _g = dd.committed("verified/spec_results_N65.csv")
    _n196, _n3, _bhy = int((_g.nw_t.abs() > 1.96).sum()), int((_g.nw_t.abs() > 3.0).sum()), int((_g.p_BHY < 0.05).sum())
    assert (len(_g), _n196, _n3, _bhy) == (65, 24, 1, 0)
    # README check 2: "Reference paper's Table I ... 0 of 9 factors survive Bonferroni (best 2.767 vs 2.77)"
    _t1 = dd.committed("verified/rederived_table1_fm.csv")
    _best = float(_t1.NW_t.abs().max())
    _bar = float(stats.norm.ppf(1 - 0.025 / len(_t1)))
    assert len(_t1) == 9 and round(_best, 3) == 2.767 and int((_t1.NW_t.abs() > _bar).sum()) == 0
    # the 2.77 bar is the two-sided 5% Bonferroni bar for 9 tests
    assert round(_bar, 2) == 2.77
    # the minimum BHY-adjusted p of the grid (REPORT_FINAL: 0.074)
    _p_top = 2 * stats.norm.sf(_g.nw_t.abs().max())
    _bhy_top = min(1.0, _p_top * len(_g) * np.sum(1 / np.arange(1, len(_g) + 1)))
    mo.callout(mo.md(f"""
**README numbers reproduced in this notebook (asserted; the notebook stops if they differ):**

1. 65-test grid: {_n196} of 65 clear |t| > 1.96, {_n3} clears 3.0, {_bhy} survive BHY (`spec_results_N65.csv`).
   The top test's BHY-adjusted p, recomputed from its t: {_bhy_top:.3f} (REPORT_FINAL: 0.074).
2. Reference Table I: best |t| {_best:.3f} against the 9-test Bonferroni bar {_bar:.2f}; 0 of 9 pass (`rederived_table1_fm.csv`).

The full-sample waterfall numbers (1.661% gross, t = 5.13) include 2020 to 2026 and are not recomputed here.
"""), kind="success")
    return


@app.cell
def _(HAVE, dd, pd):
    series = {}
    _w = dd.committed("verified/waterfall_monthly_traded.csv", date_col="Date").set_index("Date")
    series["Composite decile L/S, gross (waterfall)"] = _w.gross
    series["Composite decile L/S, fully costed (waterfall)"] = _w.after_fees
    _s = dd.committed("verified/sti_core_returns.csv", date_col="Date").set_index("Date")
    series["STI-core top-6, net"] = _s.net
    bench = _s.bm  # STI-core benchmark, used as the market proxy without licensed data
    market_label = "STI-core benchmark (committed, from 2008-04)"
    if HAVE:
        rc, _forms = dd.resmom_dev_forms()
        _dev = dd.committed("resmom/comparison_dev.csv").set_index(["signal", "weights"])
        for _sig, _lab, _key in (("MOM_12_1", "Momentum decile L/S, net (equal weight)", "momentum_12_1"),
                                 ("RESMOM", "Residual momentum decile L/S, net (equal weight)", "residual_momentum")):
            _b = dd.dev_book(rc, _forms, _sig, "equal")
            # README-level check 3: the committed development table, recomputed from raw data
            assert round(rc.summarise(_b)["net_sharpe"], 2) == _dev.loc[(_key, "equal"), "net_sharpe"]
            series[_lab] = _b.net
        bench = dd.load_market()
        market_label = "equal-weight SGX market (daily panel `mkt_ew`)"
    for _k, _v in series.items():
        dd.assert_dev(_v.index, _k)
    series = {k: v.dropna() for k, v in series.items()}
    return bench, market_label, series


@app.cell
def _(HAVE, mo, series):
    series_ui = mo.ui.dropdown(options=list(series), value=list(series)[3 if HAVE else 1], label="Return series")
    return (series_ui,)


@app.cell
def _(dd, np, pd):
    def describe(x):
        x = x.dropna()
        return {"months": len(x), "mean % / mo": x.mean() * 100, "NW t": dd.nw_t(x) if len(x) > 12 else np.nan,
                "Sharpe": dd.sharpe(x), "max DD %": dd.max_dd(x) * 100}

    PERIODS = {"2003-2007": ("2003-01-01", "2007-12-31"), "2008-2009 (GFC)": ("2008-01-01", "2009-12-31"),
               "2010-2014": ("2010-01-01", "2014-12-31"), "2015-2019": ("2015-01-01", "2019-12-31")}

    def by_period(x):
        return pd.DataFrame({k: describe(x[a:b]) for k, (a, b) in PERIODS.items()}).T
    return PERIODS, by_period, describe


@app.cell
def _(mo):
    split_ui = mo.ui.dropdown(options=[str(y) for y in range(2005, 2018)], value="2008",
                              label="Split year (first year of the 'after' sample)")
    return (split_ui,)


@app.cell
def _(PERIODS, alt, by_period, describe, mo, pd, series, series_ui, split_ui):
    _x = series[series_ui.value]
    _p = by_period(_x).reset_index(names="period")
    _p["lo"] = _p["mean % / mo"] - 2 * _p["mean % / mo"] / _p["NW t"].where(_p["NW t"].abs() > 1e-9)
    _p["hi"] = _p["mean % / mo"] + 2 * _p["mean % / mo"] / _p["NW t"].where(_p["NW t"].abs() > 1e-9)
    _y = split_ui.value
    _g = pd.DataFrame({"Date": _x.dropna().index, "growth": (1 + _x.dropna()).cumprod().values})
    _bands = pd.DataFrame([{"period": k, "start": pd.Timestamp(v[0]), "end": pd.Timestamp(v[1])} for k, v in PERIODS.items()])
    _bands["shade"] = range(len(_bands))
    _rect = alt.Chart(_bands).mark_rect(opacity=0.12).encode(
        x="start:T", x2="end:T", color=alt.Color("shade:O", scale=alt.Scale(range=["#999", "#fff"]), legend=None))
    _lbl = alt.Chart(_bands).mark_text(dy=-120, fontSize=10).encode(
        x=alt.X("mid:T"), text="period:N").transform_calculate(mid="(datum.start + datum.end) / 2")
    _ln = alt.Chart(_g).mark_line(color="#E45756").encode(
        x=alt.X("Date:T", title=None), y=alt.Y("growth:Q", scale=alt.Scale(type="log"), title="growth of 1 (log)"))
    _split = alt.Chart(pd.DataFrame({"Date": [pd.Timestamp(f"{_y}-01-01")]})).mark_rule(strokeDash=[4, 3]).encode(x="Date:T")
    _c2 = (_rect + _ln + _split + _lbl).properties(width=520, height=260,
                                                  title="Growth of 1, sub-periods shaded, dashed line = split year")
    _ab = pd.DataFrame({f"before {_y}": describe(_x[:f"{int(_y) - 1}-12-31"]),
                        f"{_y} on": describe(_x[f"{_y}-01-01":])}).T
    mo.vstack([
        mo.md("""
## 1. Sub-periods inside the development window (EXPLORATORY)

The question is whether one stretch of years carries the result. A mean with a NW t near 2 over 17 years can
come from one strong window. The split year is itself a choice: moving it and keeping the split that looks best
is one more forking path."""),
        mo.hstack([series_ui, split_ui], wrap=True),
        _c2,
        mo.md(f"What to look for: whether the line climbs in every shaded block or makes its result in one. Worst block: "
              f"**{_p.loc[_p['mean % / mo'].idxmin(), 'period']}** at {_p['mean % / mo'].min():+.2f}% a month; best: "
              f"**{_p.loc[_p['mean % / mo'].idxmax(), 'period']}** at {_p['mean % / mo'].max():+.2f}%."),
        mo.ui.table(_p.drop(columns=["lo", "hi"]).round(2), selection=None),
        mo.md(f"**Split at {_y}:**"),
        mo.ui.table(_ab.round(2).reset_index(names="sample"), selection=None),
    ])
    return


@app.cell
def _(mo):
    win_ui = mo.ui.slider(12, 60, step=6, value=36, label="Rolling window (months)", show_value=True)
    return (win_ui,)


@app.cell
def _(alt, mo, np, pd, series, series_ui, win_ui):
    _x = series[series_ui.value]
    _W = win_ui.value
    _r = (_x.rolling(_W).mean() / _x.rolling(_W).std() * np.sqrt(12)).dropna()
    _band = 1.96 * np.sqrt(12 / _W)  # approximate 95% band for an annualised Sharpe from W months, true Sharpe 0
    _d = pd.DataFrame({"Date": _r.index, "sharpe": _r.values})
    _area = alt.Chart(pd.DataFrame({"Date": [_r.index.min(), _r.index.max()], "lo": [-_band] * 2, "hi": [_band] * 2})
                      ).mark_area(opacity=0.18, color="gray").encode(x="Date:T", y="lo:Q", y2="hi:Q")
    _line = alt.Chart(_d).mark_line(color="#E45756").encode(x=alt.X("Date:T", title=None),
                                                           y=alt.Y("sharpe:Q", title="annualised Sharpe"))
    _share = float((_r.abs() > _band).mean())
    mo.vstack([
        mo.md(f"""
## 2. Rolling Sharpe (EXPLORATORY)

The grey band is where a {_W}-month Sharpe falls 95% of the time if the true Sharpe is zero:
$\\pm 1.96 \\sqrt{{12/W}} = \\pm {_band:.2f}$ (the standard error of an annualised Sharpe from $W$ monthly
observations is about $\\sqrt{{12/W}}$ when the Sharpe is small). Wiggles inside the band are noise."""),
        win_ui,
        (_area + _line).properties(width=620, height=260, title=f"{series_ui.value}: rolling {_W}-month Sharpe"),
        mo.md(f"The rolling Sharpe is outside the band in {_share:.0%} of windows. Overlapping windows are not independent."),
    ])
    return


@app.cell
def _(HAVE, bench, dd, pd):
    # Regimes known at formation: each holding month t is labelled with information to the end of t-1.
    _m = bench.dropna()
    _trail = (1 + _m).rolling(12).apply(lambda v: v.prod(), raw=True) - 1
    _vol = _m.rolling(12).std()
    _vmed = _vol.expanding(24).median()  # expanding median: no future data in the threshold
    regimes = pd.DataFrame({
        "market trend": pd.Series(pd.NA, index=_m.index, dtype="object").mask(_trail > 0, "up 12m").mask(_trail <= 0, "down 12m"),
        "market volatility": pd.Series(pd.NA, index=_m.index, dtype="object").mask(_vol > _vmed, "high vol").mask(_vol <= _vmed, "low vol"),
    })
    if HAVE:
        _ff = dd.load_fedfunds()
        _chg = _ff.diff(12)
        regimes["US rates"] = pd.Series(pd.NA, index=_ff.index, dtype="object").mask(_chg > 0.25, "rising").mask(
            _chg < -0.25, "falling").mask(_chg.abs() <= 0.25, "flat").reindex(_m.index)
    regimes = regimes.shift(1)  # label for holding month t uses data to t-1
    regimes.index = regimes.index + pd.offsets.MonthEnd(0)
    dd.assert_dev(regimes.index, "regimes")
    return (regimes,)


@app.cell
def _(alt, describe, market_label, mo, pd, regimes, series, series_ui):
    _x = series[series_ui.value]
    _rows = []
    for _col in regimes.columns:
        _lab = regimes[_col].reindex(_x.index)
        for _v in sorted(_lab.dropna().unique()):
            _rows.append({"regime": _col, "state": _v, **describe(_x[_lab == _v])})
    _t = pd.DataFrame(_rows)
    _t["label"] = _t.months.astype(int).astype(str) + " mo, t " + _t["NW t"].round(1).astype(str)
    _bar = alt.Chart().mark_bar().encode(
        y=alt.Y("state:N", title=None), x=alt.X("mean % / mo:Q", title="mean return, % a month"),
        color=alt.Color("regime:N", legend=None))
    _txt = alt.Chart().mark_text(align="left", dx=4, fontSize=10, color="#333").transform_calculate(
        lx="max(datum['mean % / mo'], 0)").encode(y="state:N", x="lx:Q", text="label:N")
    _c = alt.layer(_bar, _txt, data=_t).properties(width=360, height=70).facet(
        row=alt.Row("regime:N", title=None, header=alt.Header(labelAngle=0, labelAlign="left"))).resolve_scale(y="independent")
    mo.vstack([
        mo.md(f"""
## 3. Market regimes (EXPLORATORY)

States are known at formation: trend is the market's trailing 12-month return to the end of the previous month;
volatility is its trailing 12-month standard deviation against the expanding median (so no future data sets the
threshold); US rates (with licensed data present only, from the local FRED fed funds file) rise or fall if the
12-month change exceeds 0.25 points. Market: {market_label}."""),
        _c,
        mo.ui.table(_t.drop(columns="label").round(2), selection=None),
        mo.md("""
Labels: months in the state and the Newey-West t of its mean. Few months sit in some states (see the months column). A difference between two states needs its own t-test, and
three regime variables with two or three states each are several more tries on the same series."""),
    ])
    return


@app.cell
def _(dd, mo, pd):
    hold = dd.confirmatory_resmom().set_index(["signal", "weights"])
    dev = dd.committed("resmom/comparison_dev.csv").set_index(["signal", "weights"])
    _rows = []
    for _sch in ("equal", "inverse_vol", "hrp"):
        _r = {"weights": _sch}
        for _lab, _t in (("development", dev), ("hold-out", hold)):
            _p, _q = _t.loc[("momentum_12_1", _sch), "net_sharpe"], _t.loc[("residual_momentum", _sch), "net_sharpe"]
            _r[f"{_lab}: plain"], _r[f"{_lab}: residual"], _r[f"{_lab}: residual wins"] = _p, _q, "yes" if _q > _p else "no"
        _rows.append(_r)
    confirm = pd.DataFrame(_rows)
    _dev_wins, _hold_wins = int((confirm["development: residual wins"] == "yes").sum()), int((confirm["hold-out: residual wins"] == "yes").sum())
    # the pre-registered rule: residual beats plain in at least 2 of 3 schemes, in development and in the hold-out
    passes = _dev_wins >= 2 and _hold_wins >= 2
    assert (_dev_wins, _hold_wins, passes) == (3, 0, False)  # as recorded in results/resmom/PREREG.md
    mo.vstack([
        mo.md("""
## 4. CONFIRMATORY: residual momentum hold-out (pre-registered, scored once)

Pre-registration: `results/resmom/PREREG.md` (19 Nov 2026). Rule: residual momentum is better if its net Sharpe
beats plain 12-1 momentum's under the same weighting in at least 2 of 3 schemes, in development and then in the
hold-out (holding months 2020-01 to 2026-06). The hold-out was run once with `--final` and recorded in commit
9e86f96; a diagnostic followed in 4346920. The table below is read from `results/resmom/comparison_final.csv` and
`comparison_dev.csv`; nothing is recomputed."""),
        mo.callout(mo.md("""
**This hold-out is spent.** Any further slicing of 2020 to 2026 (by year, by regime, by weighting, by leg) is
post hoc and cannot support a new claim. This notebook deliberately has no controls here and loads no hold-out rows."""),
            kind="danger"),
        mo.md("Net Sharpe ratios. Plain = 12-1 momentum; residual = residual momentum."),
        mo.ui.table(confirm.rename(columns=lambda c: c.replace("development", "dev")), selection=None),
        mo.md(f"""
Development: residual beats plain in **{_dev_wins} of 3**. Hold-out: **{_hold_wins} of 3**. Pre-registered verdict:
**{"passes" if passes else "fails"}**, as recorded. The hold-out also shows plain momentum's net Sharpe at
{hold.loc[('momentum_12_1', 'equal'), 'net_sharpe']:.2f} (equal weight) against {dev.loc[('momentum_12_1', 'equal'), 'net_sharpe']:.2f}
in development; the recorded diagnostic (`results/resmom/holdout_diagnostic.md`) finds this is not driven by
2020 alone (0.72 without 2020-03 to 2020-12) and that the short leg is small (median 10 names). That contrast is
an observation, not a test."""),
    ])
    return


@app.cell
def _(dd, describe, mo, regimes, series):
    _k = [k for k in series if "Momentum decile" in k]
    _key = _k[0] if _k else "Composite decile L/S, fully costed (waterfall)"
    _x = series[_key]
    _d = describe(_x)
    _sub = {p: describe(_x[a:b]) for p, (a, b) in {"2003-2009": ("2003", "2009"), "2010-2019": ("2010", "2019")}.items()}
    _tr = regimes["market trend"].reindex(_x.index)
    _up, _dn = describe(_x[_tr == "up 12m"]), describe(_x[_tr == "down 12m"])
    _ = dd
    mo.md(f"""
## 5. What this notebook says

Numbers below use **{_key}**, development months.

**1. Mechanism.** If a premium is compensation for a stable risk or a stable bias, it should show up in most
sub-periods and in most market states. If it lives in one window or one state, it is either a regime-dependent
premium or a lucky stretch, and the two are hard to tell apart with 17 years of monthly data.

**2. Prior.** Momentum is known to crash after market rebounds (Daniel and Moskowitz, 2016), so a weaker or negative
momentum return after down markets was expected. The residual momentum pre-registration asked whether residual momentum
earns more net of costs than plain momentum; it stated no expected answer.

**3. Changing the assumptions.** The split year, the rolling window and the regime definition are all free choices.
Each changes the picture; none was fixed in advance, so none of the splits is a test.

**4. Why.** A sub-period of $T_s$ months has a standard error $\\sigma/\\sqrt{{T_s}}$: this book's monthly
volatility is {_x.std() * 100:.1f}%, so five years give an SE of ${_x.std() * 100:.1f}\\%/\\sqrt{{60}} \\approx
{_x.std() * 100 / 60 ** 0.5:.2f}\\%$ a month, larger than most premia. Splitting the
sample makes every piece too short to say much.

**5. Evidence (development).** Whole window: {_d['mean % / mo']:+.2f}% a month, NW t = {_d['NW t']:.2f}, Sharpe
{_d['Sharpe']:.2f}, {_d['months']} months. 2003 to 2009: {_sub['2003-2009']['mean % / mo']:+.2f}% (t = {_sub['2003-2009']['NW t']:.2f});
2010 to 2019: {_sub['2010-2019']['mean % / mo']:+.2f}% (t = {_sub['2010-2019']['NW t']:.2f}). After a rising market:
{_up['mean % / mo']:+.2f}% ({_up['months']} months); after a falling market: {_dn['mean % / mo']:+.2f}% ({_dn['months']} months).
Confirmatory (section 4): residual momentum failed its pre-registered hold-out test, 0 of 3 schemes.

**6. Limitations.** at most 17 development years (141 to 203 months per series); regime states hold as few as a few dozen
months. Regime labels use a market proxy that differs by data mode. COVID and the 2022 rate cycle are in the
hold-out and cannot be examined here. Development and hold-out conclusions can differ for reasons unrelated to the
signal (market structure, borrow supply).

**7. Update.** The development evidence for momentum on SGX is weak and unstable across periods; the one
confirmatory test in this area (residual vs plain) failed. Do not read the large hold-out Sharpe of plain momentum
as a finding: it was not the registered question.

**8. Next.** Register a regime question in advance (for example, momentum after down markets) with its own test
and bar, and keep a fresh hold-out for it; the 2020 to 2026 period has now been seen for momentum and cannot serve.
""")
    return


@app.cell
def _(mo):
    mo.callout(mo.md("""
**Interview defence**

- *Is your hold-out clean?* For residual momentum, yes once: development was locked (afe0ac5) before the single
  `--final` run (9e86f96). After that it is spent. For A3-cost, the 2020+ returns of the same signals were already
  seen in the A2 hold-out, so its queued hold-out would be descriptive only; it has not been run.
- *How do you stop yourself from peeking?* All notebooks read data through one loader that cuts every panel before
  2020-01-01 and raises if asked for later dates; hold-out result files other than the one disclosed table are refused.
- *Your rolling Sharpe is above zero in most windows. So it works?* Overlapping windows are not independent, and a
  36-month Sharpe has an SE of about 0.58; only the full-period t-statistic is a test.
- *Why not use the 2020-2026 data now that you have seen it?* Because anything tuned on it would be validated on
  data that chose it. New claims need new data or a fresh registered period.
- *Momentum did well in the hold-out; why not report that?* The registered question was residual against plain;
  reporting a different, favourable comparison after the fact is exactly what pre-registration prevents.
"""), kind="info")
    return


if __name__ == "__main__":
    app.run()
