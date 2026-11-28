# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "marimo>=0.26",
#     "numpy",
#     "pandas",
#     "scipy",
#     "statsmodels",
#     "altair",
#     "wigglystuff==0.6.2",
# ]
# ///
"""Factor construction on SGX: momentum, size and turnover, sorted into portfolios.

Development period only (holding months 1995-01 to 2019-12). Run:
    marimo edit notebooks/interactive/01_factor_construction.py
    marimo export html notebooks/interactive/01_factor_construction.py -o out.html
"""
import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="SGX factor construction")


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
# Factor construction on SGX: momentum, size, turnover

**EXPLORATORY.** Development period only: formation months 1994-12 to 2019-11, holding months
1995-01 to 2019-12. Everything here may be tuned and only generates hypotheses. Nothing here is a
test result. The hold-out starts {dd.START.date()} (`code/holdout.py`); the loader in
`devdata.py` cuts every panel before that date and raises if asked for later data.

Data mode: **{"local licensed panels (DATA_DIR)" if HAVE else "no licensed data: committed aggregates only"}**.
Returns are gross of costs (costs are notebook 02).
""")
    return


@app.cell
def _(HAVE, dd, mo):
    FACTORS = {"MOM_12_1": "Momentum 12-1", "SIZE": "Smallness (minus log market cap)",
               "Turnover": "Turnover (traded value / market cap)", "Amihud": "Amihud (panel field, |r| / last-day volume)"}
    panel = None
    if HAVE:
        panel = dd.load_panel()
        dd.assert_dev(panel.Date, "panel")  # load-time assertion: nothing on or after 2020-01-01
        panel["SIZE"] = -panel.LogMktCap  # the repository's sign: small firms score high
    mo.md("") if HAVE else mo.callout(mo.md(
        "Licensed panels not found (set `DATA_DIR`). Sections 2 to 7 need the monthly Compustat panel and are "
        "left blank; the committed development grid below and the summary at the end still show."), kind="warn")
    return FACTORS, panel


@app.cell
def _(mo):
    mo.md("""
## 1. Definitions (EXPLORATORY)

At month-end $t$, for stock $i$ in the point-in-time index list (latest June WRDS snapshot, as
`code/canonical_rerun.py`):

- **Momentum 12-1**: $\\text{MOM}_{i,t} = TRI_{i,t-1} / TRI_{i,t-12} - 1$, the panel's `MOM_12_1`.
  Skipping month $t$ avoids the one-month reversal.
- **Size**: $-\\ln(\\text{MCAP}_{i,t})$, the panel's `LogMktCap` with the repository's sign (small scores high).
- **Turnover**: $\\sum_{d \\in t} P_{i,d} V_{i,d} / \\text{MCAP}_{i,t}$, the month's traded value (unadjusted close
  times shares traded, summed over the days of the month, Compustat Security Daily) over market cap.
  An earlier version used the panel's `PX_VOLUME` times `PX_ADJ`: one day of volume, and a split-adjusted
  price that knows about later splits. That was look-ahead; see `docs/turnover_discrepancy.md`.
- **Amihud**: the panel's `Amihud`, kept for the correlation table. It behaves like $|r|$ over the last
  day's share volume, not Amihud's dollar-volume ratio (same document).

The holding return is the next month's total return, joined on the calendar (a stock with a gap gets
no return, as `canonical_rerun.py`). A held stock keeps its return even if it leaves the index.

Sort: rank the members on the factor at each rebalance, cut into $n$ equal-count buckets, hold for
$h$ months, and report bucket $n$ minus bucket 1. Example: with 120 members and $n=5$, each bucket
holds 24 names; with $n=10$, 12 names, so one stock is 8% of a bucket.
""")
    return


@app.cell
def _(alt, mo, panel):
    mo.stop(panel is None)
    _n = (panel[panel.member].dropna(subset=["MOM_12_1", "Fwd"]).groupby("Date").size()
          .rename("names").reset_index())
    _long = _n.assign(**{"per tercile": _n.names / 3, "per quintile": _n.names / 5,
                         "per decile": _n.names / 10}).melt("Date", ["per tercile", "per quintile", "per decile"],
                                                            var_name="bucket", value_name="stocks")
    _c = (alt.Chart(_long).mark_line().encode(
        x=alt.X("Date:T", title=None),
        y=alt.Y("stocks:Q", title="stocks per bucket"),
        color=alt.Color("bucket:N", sort=["per tercile", "per quintile", "per decile"], title=None))
        .properties(height=220, width="container", title="How many stocks sit in each bucket"))
    mo.vstack([
        mo.md(f"""
## 2. The universe is small (EXPLORATORY)

Point-in-time members with momentum and a next-month return: median **{_n.names.median():.0f}** stocks a
month, minimum **{_n.names.min()}** ({_n.loc[_n.names.idxmin(), 'Date']:%Y-%m}), maximum **{_n.names.max()}**.
A decile then holds {_n.names.min() // 10} to {_n.names.max() // 10} names. Few names per bucket means each
bucket's monthly return is noisy: assuming, for illustration, a single-stock idiosyncratic monthly volatility of 12%, an equal-weight
bucket of 10 names has idiosyncratic noise near $12\\%/\\sqrt{{10}} \\approx 3.8\\%$ a month, larger than
any plausible premium."""),
        _c,
    ])
    return


@app.cell
def _(dd, np, pd):
    def assign(p, factor, n, dates):
        """Bucket 1..n by factor rank among members at each rebalance date."""
        f = p[p.member & p.Date.isin(dates)].dropna(subset=[factor])
        f = f[f.groupby("Date")[factor].transform("size") >= 2 * n]
        b = f.groupby("Date")[factor].transform(
            lambda s: np.ceil(s.rank(method="first") / len(s) * n).astype(int))
        return f.assign(bucket=b.astype(int))[["Date", "SecID", "bucket", "MKT_CAP"]]

    def sort_returns(p, factor, n, hold=1, weight="equal"):
        """Monthly bucket returns by holding month. Buckets are reset every `hold` months; between
        resets the names are kept and reweighted each month (equal, or by current market cap)."""
        dates = sorted(p.Date.unique())[:-1]  # the last month has no next-month return in development
        reb = dates[::hold]
        a = assign(p, factor, n, reb).rename(columns={"Date": "reb", "MKT_CAP": "cap0"})
        months = pd.DataFrame({"Date": dates})
        months["reb"] = pd.Series(reb).reindex(np.searchsorted(reb, dates, side="right") - 1).to_numpy()
        h = months.merge(a, on="reb").merge(p[["Date", "SecID", "Fwd", "MKT_CAP"]], on=["Date", "SecID"])
        h = h.dropna(subset=["Fwd"])
        h["w"] = 1.0 if weight == "equal" else h.MKT_CAP.fillna(h.cap0)
        h["wr"] = h.w * h.Fwd
        g = h.groupby(["Date", "bucket"])
        r = (g.wr.sum() / g.w.sum()).unstack()
        cnt = g.size().unstack()
        r.index = r.index + pd.offsets.MonthEnd(1)  # holding month
        dd.assert_dev(r.index, "sort returns")
        return r, cnt, a

    def turnover(a, n):
        """Average one-way turnover of the top and bottom buckets per rebalance."""
        out = []
        for b in (1, n):
            s = a[a.bucket == b].groupby("reb").SecID.apply(set)
            out += [1 - len(x & y) / len(y) for x, y in zip(s.iloc[:-1], s.iloc[1:])]
        return float(np.mean(out))

    def stats_of(ls, hold):
        return {"mean_pct_mo": ls.mean() * 100, "nw_t": dd.nw_t(ls, 6), "sharpe": dd.sharpe(ls),
                "max_dd_pct": dd.max_dd(ls) * 100, "months": len(ls)}
    return sort_returns, stats_of, turnover


@app.cell
def _(FACTORS, mo):
    factor_ui = mo.ui.dropdown(options={v: k for k, v in FACTORS.items()}, value="Momentum 12-1", label="Factor")
    n_ui = mo.ui.slider(3, 10, value=5, label="Buckets n", show_value=True)
    hold_ui = mo.ui.dropdown(options={"1 month": 1, "3 months": 3, "6 months": 6, "12 months": 12},
                             value="1 month", label="Rebalance every")
    weight_ui = mo.ui.radio(options={"equal weight": "equal", "market-cap weight": "cap"}, value="equal weight",
                            label="Weights in a bucket", inline=True)
    return factor_ui, hold_ui, n_ui, weight_ui


@app.cell
def _(factor_ui, hold_ui, mo, n_ui, panel, sort_returns, stats_of, turnover, weight_ui):
    bucket_r = bucket_n = ls = ls_stats = ls_turn = None
    if panel is not None:
        bucket_r, bucket_n, _a = sort_returns(panel, factor_ui.value, n_ui.value, hold_ui.value, weight_ui.value)
        ls = (bucket_r[n_ui.value] - bucket_r[1]).dropna()
        ls_stats = stats_of(ls, hold_ui.value)
        ls_turn = turnover(_a, n_ui.value)
    mo.md("## 3. Portfolio sorts (EXPLORATORY, interactive)")
    return bucket_n, bucket_r, ls, ls_stats, ls_turn


@app.cell
def _(alt, bucket_n, bucket_r, factor_ui, hold_ui, ls, ls_stats, ls_turn, mo, n_ui, np, pd, weight_ui):
    mo.stop(bucket_r is None)
    _m = bucket_r.mean() * 100
    _se = bucket_r.std() / np.sqrt(bucket_r.count()) * 100
    _df = pd.DataFrame({"bucket": _m.index.astype(str), "mean": _m.values, "lo": (_m - 2 * _se).values,
                        "hi": (_m + 2 * _se).values, "names": bucket_n.median().reindex(_m.index).values})
    _base = alt.Chart(_df).encode(x=alt.X("bucket:O", sort=[str(i) for i in range(1, n_ui.value + 1)], title=f"bucket (1 = lowest {factor_ui.selected_key})"))
    _bars = _base.mark_bar(color="#4C78A8").encode(y=alt.Y("mean:Q", title="mean next-month return, %"))
    _err = _base.mark_rule(color="#333").encode(y="lo:Q", y2="hi:Q")
    _lab = _base.mark_text(dy=-8, fontSize=11).encode(y="hi:Q", text=alt.Text("names:Q", format=".0f"))
    _left = (_bars + _err + _lab).properties(height=260, width=330,
                                            title="Bucket means, ±2 SE (label: median names)")
    _cum = pd.DataFrame({"Date": ls.index, "growth": (1 + ls).cumprod().values})
    _right = (alt.Chart(_cum).mark_line(color="#E45756").encode(
        x=alt.X("Date:T", title=None), y=alt.Y("growth:Q", scale=alt.Scale(type="log"), title="growth of 1 (log)"))
        .properties(height=260, width=330, title=f"Bucket {n_ui.value} minus bucket 1, gross"))
    mo.vstack([
        mo.hstack([factor_ui, n_ui, hold_ui, weight_ui], wrap=True),
        alt.hconcat(_left, _right),
        mo.md(f"""
What to look for: a factor that sorts returns makes the bars climb (or fall) steadily from bucket 1 to
bucket {n_ui.value}. The whiskers are ±2 standard errors; most overlap, so no single bucket can be read on its own.

Top minus bottom: **{ls_stats['mean_pct_mo']:+.2f}% a month** (Newey-West t = {ls_stats['nw_t']:.2f}, 6 lags),
Sharpe {ls_stats['sharpe']:.2f}, max drawdown {ls_stats['max_dd_pct']:.0f}%, {ls_stats['months']} months.
One-way turnover of the two end buckets: {ls_turn:.0%} per rebalance, about
{ls_turn * 12 / hold_ui.value:.0%} a year. Weights: {"equal" if weight_ui.value == "equal" else "market cap"}.
"""),
    ])
    return


@app.cell
def _(mo):
    mo.md("""
## 4. The specification surface: every (n, rebalance) choice at once (EXPLORATORY)

Each cell is one long-short (bucket $n$ minus bucket 1, equal weight) for the factor chosen above.
Colour is the gross Sharpe. Click a cell to compare its growth path with the pre-set decile book. The point: there are 40 cells here, and
the best one is selected after looking. An annual Sharpe estimated from 25 years has a standard error of
about $1/\\sqrt{25} = 0.2$. If the 40 cells were independent and the true Sharpe were zero, the largest
would be about $E[\\max_{40} Z] \\times 0.2 \\approx 2.16 \\times 0.2 \\approx 0.43$. A best cell near that
level says little on its own.
""")
    return


@app.cell
def _(factor_ui, mo, np, panel, pd, sort_returns):
    NS, HOLDS = list(range(3, 11)), [1, 2, 3, 6, 12]

    @mo.cache
    def surface(factor):
        rows = []
        for _n in NS:
            for _h in HOLDS:
                _r, _, _ = sort_returns(panel, factor, _n, _h, "equal")
                _ls = (_r[_n] - _r[1]).dropna()
                rows.append({"n": _n, "hold": _h, "sharpe": _ls.mean() / _ls.std() * np.sqrt(12),
                             "mean_pct_mo": _ls.mean() * 100})
        return pd.DataFrame(rows)

    surf = surface(factor_ui.value) if panel is not None else None
    return (surf,)


@app.cell
def _(alt, mo, surf):
    _pick = alt.selection_point(fields=["n", "hold"], name="cell")
    _base = alt.Chart(surf).encode(x=alt.X("n:O", title="buckets n"), y=alt.Y("hold:O", title="rebalance every (months)"))
    surface_chart = None if surf is None else mo.ui.altair_chart((
        _base.mark_rect(stroke="black").encode(
            color=alt.Color("sharpe:Q", scale=alt.Scale(scheme="redblue", domainMid=0), title="Sharpe"),
            strokeWidth=alt.condition(_pick, alt.value(2), alt.value(0)),
            tooltip=["n", "hold", alt.Tooltip("sharpe:Q", format=".2f"), alt.Tooltip("mean_pct_mo:Q", format=".2f")]
        ).add_params(_pick)
        + _base.mark_text(fontSize=11).encode(text=alt.Text("sharpe:Q", format=".2f"))
    ).properties(height=220, width=440, title="Gross long-short Sharpe, every configuration (click a cell)"))
    return (surface_chart,)


@app.cell
def _(alt, factor_ui, mo, panel, pd, sort_returns, surf, surface_chart):
    mo.stop(surf is None)
    _sel = surface_chart.value
    _low = surf.loc[surf.sharpe.idxmin()]
    _n, _h = (int(_sel.n.iloc[0]), int(_sel.hold.iloc[0])) if len(_sel) else (int(_low.n), int(_low.hold))
    _lines = []
    for _lab, (_nn, _hh) in {f"chosen: n={_n}, every {_h} mo": (_n, _h), "pre-set decile, monthly": (10, 1)}.items():
        _r, _, _ = sort_returns(panel, factor_ui.value, _nn, _hh, "equal")
        _ls = (_r[_nn] - _r[1]).dropna()
        _lines.append(pd.DataFrame({"Date": _ls.index, "growth": (1 + _ls).cumprod().values, "book": _lab}))
    _c = alt.Chart(pd.concat(_lines)).mark_line().encode(
        x=alt.X("Date:T", title=None), y=alt.Y("growth:Q", scale=alt.Scale(type="log"), title="growth of 1 (log)"),
        color=alt.Color("book:N", title=None, legend=alt.Legend(orient="bottom"))).properties(
        height=220, width=380, title="Chosen cell against the pre-set decile")
    _n_pos = int((surf.sharpe > 0).sum())
    mo.vstack([
        mo.hstack([surface_chart, _c], align="start", wrap=True),
        mo.md(f"""
Shown: n = {_n}, rebalance every {_h} months{"" if len(_sel) else " (no click yet, so the lowest-Sharpe cell)"}. Best cell: n = {int(surf.loc[surf.sharpe.idxmax(), 'n'])},
every {int(surf.loc[surf.sharpe.idxmax(), 'hold'])} months, Sharpe {surf.sharpe.max():.2f}.
Range across the 40 cells: Sharpe {surf.sharpe.min():.2f} to {surf.sharpe.max():.2f}, median
{surf.sharpe.median():.2f}; {_n_pos} of 40 are positive. The cells share most of their stocks and months,
so they are far from independent; the 0.43 benchmark is a rough guide, not a test.
"""),
    ])
    return


@app.cell
def _(FACTORS, mo):
    a_ui = mo.ui.dropdown(options={v: k for k, v in FACTORS.items() if k != "Amihud"}, value="Smallness (minus log market cap)",
                          label="Condition on")
    b_ui = mo.ui.dropdown(options={v: k for k, v in FACTORS.items() if k != "Amihud"}, value="Momentum 12-1",
                          label="Sort within on")
    return a_ui, b_ui


@app.cell
def _(a_ui, alt, b_ui, dd, mo, np, panel, pd):
    mo.stop(panel is None)
    def double_sort(p, a, b):
        """Independent terciles on a and b among members each month; equal-weight cell returns."""
        f = p[p.member].dropna(subset=[a, b, "Fwd"]).copy()
        f = f[f.groupby("Date").SecID.transform("size") >= 30]
        for c, k in ((a, "ta"), (b, "tb")):
            f[k] = f.groupby("Date")[c].transform(lambda s: np.ceil(s.rank(method="first") / len(s) * 3).astype(int))
        g = f.groupby(["Date", "ta", "tb"])
        return g.Fwd.mean().unstack(["ta", "tb"]), g.size().unstack(["ta", "tb"])

    mo.stop(a_ui.value == b_ui.value, mo.callout("Pick two different factors.", kind="warn"))
    _r, _cnt = double_sort(panel, a_ui.value, b_ui.value)
    _cells = pd.DataFrame({"mean": _r.mean() * 100, "names": _cnt.median()}).reset_index()
    _cells["label"] = _cells.apply(lambda x: f"{x['mean']:+.2f}%  ({x.names:.0f})", axis=1)
    _sp = []
    for _ta in (1, 2, 3):
        _s = (_r[(_ta, 3)] - _r[(_ta, 1)]).dropna()
        _sp.append(f"| {_ta} | {_s.mean() * 100:+.2f} | {dd.nw_t(_s):.2f} | {_cnt[(_ta, 1)].median():.0f} |")
    _h = (alt.Chart(_cells).mark_rect().encode(
        x=alt.X("tb:O", title=f"{b_ui.selected_key} tercile (3 = highest value)"),
        y=alt.Y("ta:O", title=f"{a_ui.selected_key} tercile (3 = highest value)", sort="descending"),
        color=alt.Color("mean:Q", scale=alt.Scale(scheme="blues"), title="% / mo"))
        + alt.Chart(_cells).mark_text(fontSize=12).encode(x="tb:O", y=alt.Y("ta:O", sort="descending"), text="label:N")
    ).properties(width=420, height=220, title="Mean next-month return per cell (median names per cell)")
    mo.vstack([
        mo.md("## 5. Factor interactions: double sorts (EXPLORATORY)"),
        mo.hstack([a_ui, b_ui]),
        _h,
        mo.md(f"""
Spread of {b_ui.selected_key} (tercile 3 minus 1) inside each {a_ui.selected_key} tercile:

| {a_ui.selected_key} tercile | mean % / mo | NW t | median names per end cell |
|---|---|---|---|
{chr(10).join(_sp)}

A 3 x 3 independent sort leaves about one ninth of the members per cell, so the cells are thin.
"""),
    ])
    return


@app.cell
def _(FACTORS, alt, mo, panel, pd, sort_returns):
    mo.stop(panel is None)
    _f = list(FACTORS)
    _m = panel[panel.member].dropna(subset=_f)
    _cs = _m.groupby("Date")[_f].corr(method="spearman").groupby(level=1).mean().reindex(index=_f, columns=_f)
    _ls = {}
    for _k in _f:
        _r, _, _ = sort_returns(panel, _k, 5, 1, "equal")
        _ls[_k] = _r[5] - _r[1]
    _ts = pd.DataFrame(_ls).corr()

    def _heat(c, title):
        d = c.rename(index=FACTORS, columns=FACTORS).stack().rename("rho").reset_index()
        d.columns = ["a", "b", "rho"]
        return (alt.Chart(d).mark_rect().encode(x=alt.X("a:N", title=None, sort=list(FACTORS.values())),
                                                 y=alt.Y("b:N", title=None, sort=list(FACTORS.values())),
                                                 color=alt.Color("rho:Q", scale=alt.Scale(scheme="redblue", domain=[-1, 1]),
                                                                 legend=None))
                + alt.Chart(d).mark_text().encode(x=alt.X("a:N", sort=list(FACTORS.values())),
                                                   y=alt.Y("b:N", sort=list(FACTORS.values())),
                                                   text=alt.Text("rho:Q", format=".2f"))
                ).properties(width=230, height=230, title=title)
    mo.vstack([
        mo.md("""
## 6. Factor correlations (EXPLORATORY)

Left: the average month-by-month Spearman correlation of the raw factor values across members.
Right: the correlation of the monthly quintile long-short returns (high minus low). The two answer
different questions: the left is about which stocks the factors pick, the right about whether the
portfolios move together."""),
        alt.hconcat(_heat(_cs, "Cross-sectional rank correlation"), _heat(_ts, "Long-short return correlation")),
    ])
    return


@app.cell
def _(FACTORS, mo):
    conc_ui = mo.ui.dropdown(options={v: k for k, v in FACTORS.items()}, value="Momentum 12-1",
                             label="Factor (top quintile, i.e. bucket 5 of 5)")
    return (conc_ui,)


@app.cell
def _(alt, conc_ui, mo, np, panel, pd):
    mo.stop(panel is None)
    def _conc(f, label):
        rows = []
        for _d, _g in f.groupby("Date"):
            _w = _g.MKT_CAP / _g.MKT_CAP.sum()
            rows.append({"Date": _d, "set": label, "names held": len(_g), "effective N (cap weights)": 1 / (_w ** 2).sum(),
                         "largest weight": _w.max(), "top-5 share": _w.nlargest(5).sum()})
        return pd.DataFrame(rows)

    _all = panel[panel.member].dropna(subset=[conc_ui.value, "MKT_CAP"])
    _top = _all[_all.groupby("Date")[conc_ui.value].rank(pct=True) > 0.8]
    conc = _conc(_top, "top quintile")
    _univ = _conc(_all, "all members")
    _both = pd.concat([conc, _univ])
    _l = _both.melt(["Date", "set"], ["names held", "effective N (cap weights)"], var_name="measure", value_name="names")
    _c1 = alt.Chart(_l).mark_line().encode(
        x=alt.X("Date:T", title=None), y=alt.Y("names:Q", title="names", scale=alt.Scale(type="log")),
        color=alt.Color("set:N", title=None), strokeDash=alt.StrokeDash("measure:N", title=None)).properties(
        width=330, height=240, title="Names held vs effective N = 1 / sum(w²) (log scale)")
    _c2 = alt.Chart(_both).mark_line().encode(
        x=alt.X("Date:T", title=None), y=alt.Y("top-5 share:Q", title="top-5 names' share", axis=alt.Axis(format="%")),
        color=alt.Color("set:N", title=None)).properties(width=330, height=240, title="Share of the five largest names, cap weights")
    mo.vstack([
        mo.md("""
## 7. Portfolio weights and concentration (EXPLORATORY)

Effective number of names $N_{\\text{eff}} = 1/\\sum_i w_i^2$. Equal weights give $N_{\\text{eff}} = N$.
Example: 20 names where one holds 40% and the rest share 60% equally gives
$1/(0.4^2 + 19 \\times 0.0316^2) = 1/(0.16 + 0.019) \\approx 5.6$ names."""),
        conc_ui,
        alt.hconcat(_c1, _c2),
        mo.md(f"""
Top quintile of {conc_ui.selected_key}, cap weights: median effective N
**{conc['effective N (cap weights)'].median():.1f}** from **{conc['names held'].median():.0f}** names held; the five
largest hold a median **{conc['top-5 share'].median():.0%}**. The whole member list, cap-weighted:
effective N **{_univ['effective N (cap weights)'].median():.1f}** from **{_univ['names held'].median():.0f}** names, top five
**{_univ['top-5 share'].median():.0%}**. Cap-weighting the whole SGX list leaves about
{_univ['effective N (cap weights)'].median() / _univ['names held'].median():.0%} of its names as effective bets."""),
    ])
    return


@app.cell
def _(dd, mo):
    _g = dd.committed("verified/spec_results_N65.csv")
    _a = _g[_g.test.str.startswith("single:")].copy()
    _name = _a.test.str.replace("single:", "")
    _a["long minus short"] = [f"high {n} minus low" if s > 0 else f"low {n} minus high" for n, s in zip(_name, _a.pred_sign)]
    _compact = _a.rename(columns={"mean_pct_mo": "%/mo, net of 25 bp", "nw_t": "NW t", "n": "months"})[
        ["long minus short", "%/mo, net of 25 bp", "NW t", "months"]].round(2).reset_index(drop=True)
    _note = mo.md("""Each row is a decile long-short on the point-in-time index list, equal weight, rebalanced monthly,
**net of 25 bp one-way** and **signed by the pre-registered direction** (so SIZE is small minus big). Rebuilt
from the grid's own panel in `docs/turnover_discrepancy.md`. The sorts above are gross and high minus low, so
compare signs with care.""")
    mo.vstack([
        mo.md("""## Committed evidence: the 65-test grid's single-factor rows

Shown in both data modes (`spec_results_N65.csv`, development). Read the first column before the numbers."""),
        mo.ui.table(_compact, selection=None, page_size=10), _note,
    ])
    return


@app.cell
def _(dd, mo, panel, sort_returns, surf):
    _g = dd.committed("verified/spec_results_N65.csv").set_index("test")
    _st = dd.committed("turnover_discrepancy/steps.csv").astype({"step": str}).set_index("step")
    _rd = dd.committed("resmom/comparison_dev.csv").set_index(["signal", "weights"]).loc[("momentum_12_1", "equal")]
    if panel is None:
        _range = "(needs the licensed panel)"
        _evidence = f"""Committed development grid only (no licensed panel here): decile momentum
{_g.loc['single:MOM_12_1', 'mean_pct_mo']:+.2f}% a month (t = {_g.loc['single:MOM_12_1', 'nw_t']:.2f}), size
{_g.loc['single:SIZE', 'mean_pct_mo']:+.2f}% (t = {_g.loc['single:SIZE', 'nw_t']:.2f}), turnover
{_g.loc['single:TURNOVER', 'mean_pct_mo']:+.2f}% (t = {_g.loc['single:TURNOVER', 'nw_t']:.2f}). With `DATA_DIR` set, this
paragraph shows the same sorts recomputed from the panel."""
    else:
        _ls = {}
        for _f in ("MOM_12_1", "Turnover", "SIZE"):
            _r, _, _ = sort_returns(panel, _f, 10, 1, "equal")
            _ls[_f] = (_r[10] - _r[1]).dropna()
        _mom, _tu, _sz = _ls["MOM_12_1"], _ls["Turnover"], _ls["SIZE"]
        _m = panel[panel.member]
        _rho = _m.dropna(subset=["Turnover", "Amihud"]).groupby("Date")[["Turnover", "Amihud"]].corr(
            method="spearman").xs("Turnover", level=1)["Amihud"].mean()
        _med = _m.dropna(subset=["MOM_12_1", "Fwd"]).groupby("Date").size().median()
        _range = f"runs from {surf.sharpe.min():.2f} to {surf.sharpe.max():.2f}"
        _evidence = f"""Momentum {_mom.mean() * 100:+.2f}% a month
(NW t = {dd.nw_t(_mom):.2f}); smallness {_sz.mean() * 100:+.2f}% (t = {dd.nw_t(_sz):.2f}); turnover, high minus
low, {_tu.mean() * 100:+.2f}% (t = {dd.nw_t(_tu):.2f}); {len(_mom)} months, median {_med:.0f} members.
The grid's {_g.loc['single:TURNOVER', 'nw_t']:.2f} is low minus high net of 25 bp, so it is not directly comparable;
on the same footing the grid's construction gives t = {_st.loc['3', 'nw_t']:.2f}. The earlier t = {_st.loc['7', 'nw_t']:.2f} here came from a turnover
built with a split-adjusted price that carries later corporate actions (`docs/turnover_discrepancy.md`).
Turnover and Amihud have an average rank correlation of {_rho:.2f}."""
    mo.md(f"""
## 8. What this notebook says (EXPLORATORY)

**1. Mechanism.** Momentum: prices under-react to news, so 12-1 winners keep winning for some
months. Size: small firms are riskier and less liquid and may earn a premium. Turnover: heavily
traded stocks attract attention and optimism, and low-turnover stocks may pay a liquidity premium,
so high turnover would predict lower returns.

**2. Prior.** Momentum is weaker in Asia than in the US (Chui, Titman and Wei, 2010). The repository's
development grid has decile momentum at {_g.loc['single:MOM_12_1', 'mean_pct_mo']:.2f}% a month, t =
{_g.loc['single:MOM_12_1', 'nw_t']:.2f}; size at {_g.loc['single:SIZE', 'mean_pct_mo']:.2f}%, t = {_g.loc['single:SIZE', 'nw_t']:.2f};
turnover at {_g.loc['single:TURNOVER', 'mean_pct_mo']:.2f}%, t = {_g.loc['single:TURNOVER', 'nw_t']:.2f}
(`spec_results_N65.csv`, 1995 to 2019, net of 25 bp one-way and signed by the predicted direction). A fair prior: a positive but marginal momentum spread, no size
premium, a weak negative turnover effect (the grid's turnover row is low minus high, net of costs).

**3. Changing the assumptions.** Buckets, rebalance interval and weights all move the spread. Across
the 40 cells of section 4 the gross Sharpe of the selected factor {_range}.

**4. Why.** More buckets push the end portfolios further into the tails, so the mean spread grows, but
each end bucket holds fewer names, so its noise grows like $1/\\sqrt{{N}}$. Mean over SE gives
$t \\approx \\bar r / (\\sigma/\\sqrt{{T}})$: with $T = 300$ months, a 1% monthly spread needs $\\sigma$ below
about 8.7% a month to reach $t = 2$. Longer holding cuts turnover roughly by $1/h$ but lets the signal decay.

**5. Evidence here (development, gross, decile, equal weight).** {_evidence}

**6. Limitations.** Gross of costs. The residual momentum study's development decile book on the same
universe made {_rd.gross_ann_pct:.2f}% a year gross and {_rd.net_ann_pct:.2f}% net at
{_rd.turnover_ann_pct:.0f}% annual one-way turnover and a {_rd.avg_hold_half_spread_bp:.0f} bp half-spread
(`comparison_dev.csv`). Few names per bucket. The panel's `Amihud` field is a one-day share-volume ratio.
The sorts here are new code, not a registered test, and the surface was searched.

**7. Update.** Momentum: weak positive gross evidence whose t-statistic depends on the bucket count;
none of the grid's 65 tests survives BHY. Turnover: no effect once it is measured cleanly. The strong number an
earlier version showed was leakage, a reminder to look for look-ahead before looking for economics.

**8. Next.** Rebuild the panel's `Amihud` from daily dollar volume and check whether the composite's liquidity
leg changes. Any turnover hypothesis would need a written pre-registration before any test on new data.
""")
    return


@app.cell
def _(mo):
    mo.callout(mo.md("""
**Interview defence**

- *Why terciles or quintiles, not deciles?* 97 to 289 members a month. A decile can hold 9 names, so one stock is
  over 10% of a leg; at an assumed 12% idiosyncratic monthly volatility the leg mean carries about $12\\%/\\sqrt{9} = 4\\%$ of noise.
- *Is your momentum result data-mined?* Section 4 shows 40 variants of one sort; the repository's grid has 65 tests
  and none survives BHY. I quote the pre-set decile cell, not the best cell.
- *What is effective N?* $1/\\sum w^2$: the number of equal bets with the same concentration. Section 7 gives it for
  cap-weighted buckets.
- *Look-ahead?* Factors at $t$ use data to $t$ (momentum skips month $t$), the return is month $t+1$ joined on the
  calendar, membership is the June snapshot known at $t$, and the loader stops at 2019-12-31.
- *Why is gross not the answer?* The decile momentum book turns over about 450% a year one-way; at a 60 bp
  half-spread on both legs that is about $4 \\times 4.5 \\times 0.6\\% \\approx 11\\%$ a year, more than the 9% gross it earns.
"""), kind="info")
    return


if __name__ == "__main__":
    app.run()
