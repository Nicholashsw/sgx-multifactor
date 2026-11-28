# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "marimo>=0.26",
#     "numpy",
#     "pandas",
#     "scipy",
#     "statsmodels",
#     "altair",
#     "ta==0.11.0",
# ]
# ///
"""Costs, constraints and trade-offs on SGX: what trading costs do to the books the repository built.

Interactive parts use development data only (holding months 2003-01 to 2019-12). Run:
    marimo edit notebooks/interactive/02_costs_constraints_tradeoffs.py
"""
import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="SGX costs and trade-offs")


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
# Costs, constraints and trade-offs

**Question: how much of a gross factor return survives SGX trading costs?**

Labels: **EXPLORATORY** = development data only (holding months to 2019-12), may be varied.
**COMMITTED, DISPLAY ONLY** = a published full-sample (2003 to 2026) aggregate of the frozen strategy
(`STRATEGY_FREEZE.md`), shown as is and not tuned. No hold-out file is read. The A3-cost hold-out (`a3_holdout.csv`) is queued and not run; `devdata.committed`
refuses it and the other hold-out files. The hold-out starts {dd.START.date()}.

Data mode: **{"local licensed panels (DATA_DIR)" if HAVE else "no licensed data: committed aggregates only"}**.
""")
    return


@app.cell
def _(mo):
    mo.md("""
## 1. How costs scale (EXPLORATORY)

For a long-short book rebalanced monthly, with one-way turnover $\\tau$ per leg per month (the share of a leg
replaced), half-spread $s$ and a borrow fee $f$ a year on the short leg:

$$ r^{\\text{net}}_t \\approx r^{\\text{gross}}_t - \\underbrace{2\\tau_L s_L - 2\\tau_S s_S}_{\\text{buy and sell, each leg}} - f/12 .$$

Worked example with the residual momentum study's development numbers (`results/resmom/comparison_dev.csv`,
plain momentum, equal weight): annual one-way turnover 450% means $\\tau \\approx 0.375$ a month, and the held
half-spread is about 60 bp. Spread cost $\\approx 2 \\times 2 \\times 0.375 \\times 0.60\\% = 0.90\\%$ a month,
about 10.8% a year, against 9.06% a year gross. The book loses money before the borrow fee.

**Move the slider:** it multiplies every Corwin-Schultz half-spread by $m$ (fees unchanged). Predict first: at what
$m$ does plain momentum stop paying? (Books from `code/resmom_compare.py`, computed at $m=0$ and $m=1$ and
interpolated, since spread cost is linear in $m$; a direct run at $m=0.5$ checks this.)
""")
    return


@app.cell
def _(HAVE, dd, mo, pd):
    books = rc = None
    if HAVE:
        with mo.status.spinner("Building development formations (about 10 s) and 12 books (about 30 s)"):
            rc, _forms = dd.resmom_dev_forms()
            _forms0 = dd.scale_costs(_forms, 0.0)
            books = {}
            for _sig in ("MOM_12_1", "RESMOM"):
                for _sch in ("equal", "inverse_vol", "hrp"):
                    books[(_sig, _sch)] = (dd.dev_book(rc, _forms0, _sig, _sch), dd.dev_book(rc, _forms, _sig, _sch))
            # check the linear interpolation against a direct run at m = 0.5
            _half = dd.dev_book(rc, dd.scale_costs(_forms, 0.5), "MOM_12_1", "equal")
            _b0, _b1 = books[("MOM_12_1", "equal")]
            assert (_half.net - (0.5 * _b0.net + 0.5 * _b1.net)).abs().max() < 1e-12
        # m = 1 must reproduce the committed development table (results/resmom/comparison_dev.csv)
        _dev = dd.committed("resmom/comparison_dev.csv").set_index(["signal", "weights"])
        _name = {"MOM_12_1": "momentum_12_1", "RESMOM": "residual_momentum"}
        for (_sig, _sch), (_, _b1) in books.items():
            _s = rc.summarise(_b1)
            _c = _dev.loc[(_name[_sig], _sch)]
            assert round(_s["net_sharpe"], 2) == _c.net_sharpe and round(_s["gross_ann_pct"], 2) == _c.gross_ann_pct, (_sig, _sch)
    _out = mo.callout(mo.md(
        "Licensed panels not found (set `DATA_DIR`): the cost sweep needs them. The committed development "
        "table is shown below instead."), kind="warn") if not HAVE else mo.callout(mo.md(
        "Reproduced in this notebook: all six cells of `results/resmom/comparison_dev.csv` "
        "(gross annual return and net Sharpe, to 2 decimals) at $m = 1$."), kind="success")
    _out
    return books, rc


@app.cell
def _(mo):
    m_ui = mo.ui.slider(0.0, 2.0, step=0.1, value=1.0, label="Half-spread multiplier m", show_value=True)
    fee_ui = mo.ui.switch(value=True, label="Charge the Markit borrow fee")
    return fee_ui, m_ui


@app.cell
def _(books, dd, fee_ui, m_ui, np, pd, rc):
    cost_curve = cost_table = None

    def at(b0, b1, m, fee=True):
        """Net returns at multiplier m; without the fee, add back gross - net at m = 0."""
        net = (1 - m) * b0.net + m * b1.net
        return net if fee else net + (b0.gross - b0.net)

    _rows, _curve = [], []
    for (_sig, _sch), (_b0, _b1) in (books or {}).items():
        _lab = f"{'momentum' if _sig == 'MOM_12_1' else 'residual mom.'} / {_sch}"
        for _m in np.round(np.arange(0, 2.01, 0.1), 2):
            _curve.append({"book": _lab, "m": _m, "sharpe": dd.sharpe(at(_b0, _b1, _m, fee_ui.value))})
        _n = at(_b0, _b1, m_ui.value, fee_ui.value)
        _s = rc.summarise(_b1.assign(net=_n))  # the repository's summary: compounded annual returns
        _gap = (_b0.net - _b1.net).mean()  # monthly spread cost at m = 1
        _fee = (_b0.gross - _b0.net).mean() if fee_ui.value else 0.0
        _rows.append({"book": _lab, "gross % / yr": _s["gross_ann_pct"], "net % / yr": _s["net_ann_pct"],
                      "net Sharpe": _s["net_sharpe"], "net max DD %": _s["net_max_dd_pct"],
                      "turnover % / yr": _s["turnover_ann_pct"], "months": _s["months"],
                      "break-even m": (_b1.gross.mean() - _fee) / _gap if _gap > 0 else np.nan})
    if books is not None:
        cost_table, cost_curve = pd.DataFrame(_rows), pd.DataFrame(_curve)
    return cost_curve, cost_table


@app.cell
def _(alt, cost_curve, cost_table, fee_ui, m_ui, mo):
    mo.stop(cost_table is None)
    _cc = cost_curve.assign(signal=cost_curve.book.str.split(" / ").str[0], weights=cost_curve.book.str.split(" / ").str[1])
    _x = alt.X("m:Q", title="half-spread multiplier m (1 = Corwin-Schultz estimate)")
    _y = alt.Y("sharpe:Q", title="net Sharpe, development")
    _chart_b = alt.layer(alt.Chart().mark_line().encode(x=_x, y=_y, color=alt.Color("weights:N", title="weights")),
                         alt.Chart().mark_rule(color="gray").encode(y=alt.datum(0)),
                         alt.Chart().mark_rule(strokeDash=[4, 3]).encode(x=alt.datum(m_ui.value)),
                         data=_cc).properties(width=300, height=240).facet(column=alt.Column("signal:N", title=None))
    _tab = cost_table[["book", "break-even m", "net Sharpe", "net % / yr", "gross % / yr", "turnover % / yr", "net max DD %"]]
    mo.vstack([
        mo.hstack([m_ui, fee_ui]),
        _chart_b,
        mo.md("Where a line crosses the grey zero line is that book's break-even $m$. The dashed line is the slider. "
              "Residual momentum crosses later than plain momentum in every weighting: it survives larger spreads."),
        mo.ui.table(_tab.round(2), selection=None),
        mo.md(f"""
Annual returns are compounded, as in `code/resmom_compare.py`, so at $m = 1$ with the fee this table equals
`comparison_dev.csv`. Break-even $m$: the spread multiplier at which the arithmetic mean net return is zero
{"with" if fee_ui.value else "without"} the fee. Compounding drags a volatile book below its arithmetic mean
(roughly by $\\sigma^2/2$), so a book can have a break-even slightly above 1 and still lose money compounded. At $m$ = {m_ui.value:.1f}, {int((cost_table['net % / yr'] > 0).sum())} of 6 books compound to a positive net return.
"""),
    ])
    return


@app.cell
def _(HAVE, dd, mo):
    _dev = dd.committed("resmom/comparison_dev.csv")
    _t = mo.ui.table(_dev.drop(columns=["first", "last"]), selection=None)
    _title = "The committed development table (`results/resmom/comparison_dev.csv`, holding months 2003-01 to 2019-12)"
    # with data the live table above reproduces it, so it is folded away; without data it is the evidence
    mo.accordion({_title: _t}) if HAVE else mo.vstack([mo.md(f"### {_title}"), _t])
    return


@app.cell
def _(alt, dd, mo):
    g65 = dd.committed("verified/spec_results_N65.csv")
    _g = g65[g65.part == "B"].copy()
    _g["neutral"] = _g.neutral.map({True: "sector-neutral", False: "raw"})
    _g["book"] = _g.portfolio.map({"ls": "long-short", "long": "long-only"})
    # only the plotted columns: all-NaN and bool columns left in the frame made the selectable scatter render empty
    _g = _g[["test", "universe", "neutral", "book", "sharpe", "nw_t", "turnover", "deflated_SR_prob"]]
    _brush = alt.selection_interval(name="brush")
    _sc = alt.Chart(_g).mark_circle(size=80, opacity=0.85).encode(
        x=alt.X("turnover:Q", title="one-way turnover per month"),
        y=alt.Y("sharpe:Q", title="Sharpe after a flat 25 bp"),
        color=alt.condition(_brush, alt.Color("book:N", title=None), alt.value("lightgray")),
        tooltip=["test", "universe", alt.Tooltip("sharpe:Q", format=".2f"), alt.Tooltip("nw_t:Q", format=".2f"),
                 alt.Tooltip("turnover:Q", format=".2f"), alt.Tooltip("deflated_SR_prob:Q", format=".2f")],
    ).add_params(_brush).properties(width=380, height=300, title="48 composite variants: Sharpe vs turnover (brush)")
    _h = alt.Chart(_g).mark_bar().encode(
        x=alt.X("nw_t:Q", bin=alt.Bin(step=0.5), title="Newey-West t"), y=alt.Y("count()", title="variants"),
        color=alt.Color("book:N", title=None)).transform_filter(_brush).properties(
        width=260, height=300, title="t-statistics of the brushed variants")
    _bar = alt.Chart({"values": [{"t": 1.96}, {"t": 3.0}]}).mark_rule(color="black", strokeDash=[4, 3]).encode(x="t:Q")
    grid_chart = mo.ui.altair_chart(alt.hconcat(_sc, _h + _bar))
    mo.vstack([
        mo.md("""
## 2. Trade-offs across existing configurations (EXPLORATORY, committed development grid)

The repository's 65-test grid (`spec_results_N65.csv`, development 1995-01 to 2019-12) includes 48
composite variants. Its returns are after a flat 25 bp one-way cost on realised turnover (pre-registration section 6;
confirmed for the single-factor rows in `docs/turnover_discrepancy.md`), not after SGX's measured spreads. The variants: universe (index or liquid) x raw or sector-neutral ranking x three ways to combine factors x
equal or cap weights x long-short or long-only. Brush the scatter to see the t-statistics of a region. Dashed
lines: t = 1.96 and t = 3.0 (the Harvey, Liu and Zhu 2016 hurdle for a new factor)."""),
        grid_chart,
    ])
    return (g65,)


@app.cell
def _(g65, mo):
    _b = g65[g65.part == "B"]
    _ls, _lo = _b[_b.portfolio == "ls"], _b[_b.portfolio == "long"]
    mo.md(f"""
Long-short variants: median Sharpe {_ls.sharpe.median():.2f} at median turnover {_ls.turnover.median():.2f} a month.
Long-only: median Sharpe {_lo.sharpe.median():.2f} at turnover {_lo.turnover.median():.2f}. The long-short books
trade about {_ls.turnover.median() / _lo.turnover.median():.1f} times as much. Both already pay a flat 25 bp one-way;
SGX half-spreads are larger than that for most names (section 1), and every extra basis point costs the long-short
books about twice as much, so at realistic spreads the long-only books keep more. Highest deflated-Sharpe probability in the grid: {g65.deflated_SR_prob.max():.2f}
(the usual bar is 0.95).
""")
    return


@app.cell
def _(dd, pd):
    _k = (dd.RESULTS / "kalman" / "test_count.txt").read_text()
    _kal = int([l for l in _k.splitlines() if l.startswith("total:")][0].split()[1])
    families = pd.DataFrame([
        ("65-test specification grid", 65, "spec_results_N65.csv", "1995-2019"),
        ("Price-signal family (52-week high etc.)", len(dd.committed("verified/multiple_testing.csv")),
         "multiple_testing.csv", "full sample"),
        ("Cen A1 replication", len(dd.committed("cen_replication/a1_replication.csv")), "a1_replication.csv", "2012-2022"),
        ("Cen A2 extension", len(dd.committed("cen_replication/a2_dev.csv")), "a2_dev.csv", "2003-2019"),
        ("A3-cost timing rules", int(dd.committed("cen_replication/a3_dev.csv").test.sum()), "a3_dev.csv", "2003-2019"),
        ("Residual momentum cells", 6, "resmom/comparison_dev.csv", "2003-2019"),
        ("News layer", len(dd.committed("news_text/drift_dev.csv")), "drift_dev.csv", "2003-2019"),
        ("Kalman extension", _kal, "kalman/test_count.txt", "daily"),
    ], columns=["family", "tests", "source", "window"])
    return (families,)


@app.cell
def _(mo):
    M_ui = mo.ui.slider(1, 1000, value=65, label="Number of tests M", show_value=True)
    return (M_ui,)


@app.cell
def _(M_ui, alt, families, g65, mo, np, pd, stats):
    def bar(M):
        return stats.norm.ppf(1 - 0.025 / M)  # two-sided 5% Bonferroni

    def emax(M):
        """Expected largest of M independent |N(0,1)|: integral of 1 - P(max <= x)."""
        x = np.linspace(0, 10, 4001)
        return float(np.trapezoid(1 - (2 * stats.norm.cdf(x) - 1) ** M, x))

    _Ms = np.unique(np.round(np.logspace(0, 3, 80)).astype(int))
    _curve = pd.DataFrame({"M": _Ms, "Bonferroni bar": [bar(m) for m in _Ms],
                           "expected max |t| under the null": [emax(m) for m in _Ms]})
    _l = _curve.melt("M", var_name="line", value_name="tval")
    _c = alt.Chart(_l).mark_line().encode(
        x=alt.X("M:Q", scale=alt.Scale(type="log"), title="number of tests M (log)"),
        y=alt.Y("tval:Q", title="|t|"), color=alt.Color("line:N", title=None,
                                                         scale=alt.Scale(range=["#4C78A8", "#E45756"])))
    _pt = alt.Chart(families.assign(t=[bar(m) for m in families.tests])).mark_point(size=90, filled=True).encode(
        x="tests:Q", y="t:Q", shape=alt.Shape("family:N", title="test family"),
        color=alt.value("black"), tooltip=["family", "tests", "window"])
    _rule = alt.Chart({"values": [{"M": M_ui.value}]}).mark_rule(strokeDash=[4, 3]).encode(x="M:Q")
    _total = int(families.tests.sum())
    _pass = int((g65.nw_t.abs() > bar(M_ui.value)).sum())
    mo.vstack([
        mo.md("""
## 3. The multiple-testing problem, made visible (EXPLORATORY)

The two-sided Bonferroni bar for $M$ tests at 5% is $t^* = \\Phi^{-1}(1 - 0.025/M)$. Under the null, the
expected largest of $M$ independent |t| is $E[\\max] = \\int_0^\\infty 1 - (2\\Phi(x) - 1)^M \\, dx$, which grows
roughly like $\\sqrt{2 \\ln 2M}$. Example: $M = 65$ gives $t^* = 3.36$ and an expected maximum of about 2.6.
The grid's one |t| above 3 (3.67) clears that Bonferroni bar. The repository uses Benjamini-Hochberg-Yekutieli,
which allows for dependence between tests and for the top test multiplies Bonferroni's p by
$\\sum_{i=1}^{65} 1/i \\approx 4.75$: $0.0155 \\times 4.75 \\approx 0.074$, the minimum adjusted p in REPORT_FINAL, so nothing passes."""),
        M_ui,
        (_c + _pt + _rule).properties(width=620, height=300, title="Bonferroni bar vs number of tests; dots: this repository's test families"),
        mo.md(f"""
At M = {M_ui.value}: bar **t = {bar(M_ui.value):.2f}**. Of the 65 grid tests, **{_pass}** clear it (at 1.96: 24; at 3.0: 1).
Registered tests listed in the repository's result files: **{_total}** across {len(families)} families
(table below), before counting the four weightings, four cost conventions, the long-only book and eight
overlays named in `STRATEGY_FREEZE.md` and the README. Against all {_total}, Bonferroni asks for t = {bar(_total):.2f}.
Tests within a family are correlated, which makes Bonferroni conservative; the repository's BHY control passes none
of the 65 grid tests.
"""),
        mo.ui.table(families, selection=None),
    ])
    return


@app.cell
def _(alt, dd, mo):
    _c = dd.committed("verified/constrained_backtest.csv")
    _c["label"] = _c.apply(lambda r: f"{r.alpha_mo:+.2f}%  t={r.t:.2f}", axis=1)
    _b = alt.Chart(_c).mark_bar(color="#4C78A8").encode(
        y=alt.Y("spec:N", sort=None, title=None), x=alt.X("alpha_mo:Q", title="alpha, % a month"))
    _t = alt.Chart(_c).mark_text(align="left", dx=4).encode(y=alt.Y("spec:N", sort=None), x="alpha_mo:Q", text="label:N")
    mo.vstack([
        mo.md("""
## 4. Sector and beta constraints (COMMITTED, DISPLAY ONLY)

`results/verified/constrained_backtest.csv`, the STI-core book (REPORT_FINAL ledger E16), full sample including
2020 onward. Not recomputed here and not tuned."""),
        (_b + _t).properties(width=440, height=180),
        mo.md(f"""
The 33% sector cap moves alpha from {_c.alpha_mo[0]:.2f} to {_c.alpha_mo[2]:.2f}% a month. One possible reason, not tested here:
the unconstrained book is crowded into Financials and REITs (61% of months, REPORT_FINAL E17), and a cap
swaps some of those names for others that did better over this sample. These are 5 specifications chosen after the base result was known, so the
best one (t = {_c.t.max():.2f}) needs the multiple-testing haircut above before it means anything.
"""),
    ])
    return


@app.cell
def _(alt, dd, mo):
    _k = dd.committed("verified/capacity_analysis.csv")
    _k["AUM S$m"] = _k.AUM / 1e6
    _k["infeasible share"] = _k.infeasible_months / _k.total_months
    _k["net alpha % / mo"] = _k.alpha_mo * 100
    _base = alt.Chart(_k).encode(x=alt.X("AUM S$m:Q", scale=alt.Scale(type="log"), title="assets, S$ million (log)"))
    _a = _base.mark_line(point=True, color="#4C78A8").encode(y=alt.Y("net alpha % / mo:Q", title="net alpha, % a month"))
    _i = _base.mark_line(point=True, color="#E45756").encode(
        y=alt.Y("infeasible share:Q", title="months infeasible", axis=alt.Axis(format="%")))
    mo.vstack([
        mo.md("""
## 5. Capacity (COMMITTED, DISPLAY ONLY)

`results/verified/capacity_analysis.csv`: the STI-core book at a 10% participation cap, 218 months, full sample."""),
        alt.hconcat(_a.properties(width=300, height=220, title="Net alpha"),
                    _i.properties(width=300, height=220, title="Share of months the book cannot be filled")),
        mo.md(f"""
Net alpha barely moves with size ({_k['net alpha % / mo'].iloc[0]:.2f} to {_k['net alpha % / mo'].iloc[-1]:.2f}% a month
from SGD 1m to SGD 1bn) because the six names are large; what binds is feasibility: {_k['infeasible share'][3]:.0%} of months
at SGD 50m and {_k['infeasible share'][6]:.0%} at SGD 200m.
"""),
    ])
    return


@app.cell
def _(alt, dd, mo):
    _w = dd.committed("verified/waterfall_schemes_traded_days.csv")
    _w = _w[(_w.Score == "Composite") & (_w.Book == "Long-short")
            & ((_w.Costing == "Traded") | (_w.Stage == "1. Gross signal"))]
    mo.vstack([
        mo.md("""
## 6. The frozen strategy's cost waterfall (COMMITTED, DISPLAY ONLY)

`results/verified/waterfall_schemes_traded_days.csv`, composite decile long-short, 2003 to 2026, costs on the names
traded. This is the README's headline: gross 1.661% a month (t = 5.13) falls to 0.366% (t = 1.08) fully costed."""),
        mo.ui.table(_w[["Stage", "Alpha%mo", "t", "Ann%", "Sharpe", "MaxDD%", "Turnover"]].reset_index(drop=True), selection=None),
    ])
    return


@app.cell
def _(dd, g65, mo):
    _d = dd.committed("resmom/comparison_dev.csv").set_index(["signal", "weights"])
    _m = _d.loc[("momentum_12_1", "equal")]
    _r = _d.loc[("residual_momentum", "equal")]
    _w = dd.committed("verified/waterfall_schemes_traded_days.csv")
    _a2 = dd.committed("cen_replication/a2_dev_cost_robustness.csv")
    _hs = _a2[(_a2.check == "half_spread") & (_a2.signal == "wr") & (_a2.horizon == "weekly")].iloc[0]
    _a2d = dd.committed("cen_replication/a2_dev.csv")
    _wr = _a2d[(_a2d.family == "tradability") & (_a2d.signal == "wr") & (_a2d.horizon == "weekly")].iloc[0]
    mo.md(f"""
## 7. What this notebook says

**1. Mechanism.** A cross-sectional signal earns a gross spread; trading it costs about
$2\\tau s$ per leg per month plus the borrow fee on shorts. Cost grows with turnover and with the spreads of the
names traded, and SGX signals concentrate in small, illiquid, expensive names.

**2. Prior.** Costs on SGX are high: the repository's README already says the preset composite falls from 1.661%
a month gross (t = 5.13) to 0.366% (t = 1.08) fully costed. The prior for any high-turnover book was that it
does not survive costs.

**3. Changing the assumptions.** The half-spread multiplier in section 1 moves every development book's net Sharpe
along a straight line in costs; the break-even multiplier says how wrong the spread estimate must be for the
conclusion to flip.

**4. Why.** Net = gross minus $m \\times$ (spread cost) minus fee. For plain momentum (equal weight, development) the
gross return is {_m.gross_ann_pct:.2f}% a year, one-way turnover {_m.turnover_ann_pct:.0f}% a year and the held half-spread
{_m.avg_hold_half_spread_bp:.0f} bp, so spreads alone take roughly $4 \\times {_m.turnover_ann_pct / 100:.2f} \\times {_m.avg_hold_half_spread_bp / 100:.2f}\\% \\approx
{4 * _m.turnover_ann_pct / 100 * _m.avg_hold_half_spread_bp / 100:.1f}\\%$ a year.

**5. Evidence (development, committed and reproduced).** Plain momentum, equal weight: {_m.gross_ann_pct:.2f}% gross,
{_m.net_ann_pct:.2f}% net a year, net Sharpe {_m.net_sharpe:.2f}. Residual momentum, equal weight: {_r.gross_ann_pct:.2f}%
gross, {_r.net_ann_pct:.2f}% net, Sharpe {_r.net_sharpe:.2f} (`comparison_dev.csv`). The A2 weekly Williams %R book has
net t = {_wr.t:.2f} at full spreads in development (`a2_dev.csv`) and t = {_hs.net_t:.2f} at half spreads
(`a2_dev_cost_robustness.csv`): the verdict depends on the spread estimate. In the 65-test grid none of 65 survives BHY
and the best deflated-Sharpe probability is {g65.deflated_SR_prob.max():.2f}.

**6. Limitations.** Corwin-Schultz spreads are estimated from daily highs and lows, not quotes; they can be off by a
factor that the slider explores but cannot settle. No market impact beyond the spread. The constraint and capacity
tables are full-sample, committed, and cover the STI-core book, not the broad decile books. The test count is a lower
bound: exploratory runs before registration are not logged.

**7. Update.** The binding problem on SGX is cost, not signal. A book whose break-even multiplier is below 1 should
be treated as untradable at its estimated spreads; a result that flips between 0.5x and 1x spreads is fragile.

**8. Next.** Measure real quoted spreads for a sample of months to calibrate $m$; design books for turnover from the
start (banding, A3-cost style, chosen on development only); pre-register one low-turnover book before any
further hold-out is spent.
""")
    return


@app.cell
def _(mo):
    mo.callout(mo.md("""
**Interview defence**

- *Why does momentum work gross and fail net?* About 450% annual one-way turnover at about 60 bp half-spread costs
  roughly 11% a year in spreads against 9% a year gross, before a borrow fee of several percent a year on the shorts.
- *How do you know your cost model is not too harsh?* I don't, which is why the break-even multiplier is shown. The A2
  Williams %R book only becomes positive at half spreads.
- *How many tests did you run?* At least the number in section 3's table, which comes from the committed result
  files; against that many, Bonferroni needs |t| above about 3.9. The 65-test grid alone has zero BHY survivors.
- *Why do sector caps raise alpha?* I can't claim they do. Five constraint variants were tried after the base result;
  the best (t = 3.08) has to be judged against a bar for five tries (2.58) and against the full test count.
- *What is the capacity?* For the STI-core book about SGD 50m at 10% participation, limited by being able to fill
  positions rather than by cost.
"""), kind="info")
    return


if __name__ == "__main__":
    app.run()
