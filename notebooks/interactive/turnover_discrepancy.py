"""Why notebook 01's turnover sort (t about -3.8) and the 65-test grid's single:TURNOVER (t = -0.72) differ.

Development window only: formation months up to 2019-11, holding months up to 2019-12. Every read goes
through devdata.py, which cuts at the hold-out start. Writes aggregates only (means, t-statistics, months)
to results/turnover_discrepancy/. See docs/turnover_discrepancy.md.

Run:  python notebooks/interactive/turnover_discrepancy.py
      (SGX_GRID_PANEL=/path/to/sgp_panel_monthly.csv adds the rows rebuilt on the grid's own panel)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

sys.path.insert(0, str(Path(__file__).resolve().parent))
import devdata as dd  # noqa: E402

OUT = dd.RESULTS / "turnover_discrepancy"
COST = 0.0025  # the grid's baseline cost: 25 bp one-way (PRE_REGISTRATION section 6)


def decile_ls(df, sig, fwd, sign=1, n=10, cost=0.0, weight=None, key="SecID"):
    """Top minus bottom bucket of sign * sig, equal weight (or `weight`), monthly. Names are ranked on the
    signal, then each bucket averages the returns it has (as notebook 01). With cost, each leg pays
    2 * cost per unit of its one-way name turnover (sell the leavers, buy the joiners)."""
    out, prev = {}, None
    for d, x in df.dropna(subset=[sig]).groupby("Date"):
        if len(x) < 2 * n or x[fwd].isna().all():
            continue
        b = np.ceil((sign * x[sig]).rank(method="first") / len(x) * n).astype(int)
        w = (x[weight] if weight else pd.Series(1.0, index=x.index)).where(x[fwd].notna())
        r = (w * x[fwd]).groupby(b).sum() / w.groupby(b).sum()
        legs = {k: set(x.loc[b == k, key]) for k in (1, n)}
        to = sum(1 - len(legs[k] & prev[k]) / len(legs[k]) for k in (1, n)) if prev else 0.0
        prev = legs
        out[d] = r[n] - r[1] - 2 * cost * to
    s = pd.Series(out)
    dd.assert_dev(s.index + pd.offsets.MonthEnd(1), "holding months")
    return s


def row(step, change, s, note=""):
    return {"step": step, "change": change, "mean_pct_mo": round(s.mean() * 100, 3),
            "nw_t": round(dd.nw_t(s, 6), 2), "months": len(s), "note": note}


def fm_slope(df, sig, controls, fwd="Fwd"):
    """Fama-MacBeth slope on the cross-sectional rank of sig (0..1), with ranked controls; NW(6) t."""
    sl = []
    for _, x in df.dropna(subset=[sig, fwd] + controls).groupby("Date"):
        if len(x) < 20:
            continue
        X = x[[sig] + controls].rank(pct=True)
        sl.append(sm.OLS(x[fwd].values, sm.add_constant(X.values)).fit().params[1])
    sl = pd.Series(sl)
    return sl.mean() * 100, dd.nw_t(sl, 6), len(sl)


def main():
    OUT.mkdir(exist_ok=True)
    gridA = dd.committed("verified/spec_results_N65.csv").set_index("test")
    grid = gridA.loc["single:TURNOVER"]
    rows = [{"step": "0", "change": "65-test grid as published (spec_results_N65.csv): long LOW minus short HIGH "
             "turnover, net of 25 bp one-way", "mean_pct_mo": round(grid.mean_pct_mo, 3),
             "nw_t": round(grid.nw_t, 2), "months": int(grid.n), "note": "committed; not recomputed"}]

    g = dd.load_grid_panel()
    if g is not None:  # the grid's own panel: InIndex universe, Turnover = 21 x mean daily traded value / mcap
        g = g[(g.InIndex == 1) & (g.Date >= "1995-01-01")]
        a = dict(df=g, sig="Turnover", fwd="Fwd_Ret_1M", key="gvkey")
        rows += [row("1", "grid panel, rebuilt: low minus high, net of 25 bp one-way", decile_ls(**a, sign=-1, cost=COST),
                     "formations 1995-01 to 2019-11; one month fewer than the grid"),
                 row("2", "same, gross of costs", decile_ls(**a, sign=-1)),
                 row("3", "same, gross, HIGH minus LOW (the notebook's direction)", decile_ls(**a, sign=1))]
        # the same construction for all eight part-A tests, against the grid file
        part_a = []
        for sig, test in (("MOM_12_1", "MOM_12_1"), ("MOM_6_1", "MOM_6_1"), ("BM", "BM"), ("DY", "DY"), ("ROE", "ROE"),
                          ("LogMktCap", "SIZE"), ("Turnover", "TURNOVER"), ("Amihud", "AMIHUD")):
            t = gridA.loc[f"single:{test}"]
            s = decile_ls(g, sig, "Fwd_Ret_1M", sign=int(t.pred_sign), cost=COST, key="gvkey")
            part_a.append({"test": test, "grid_mean_pct_mo": round(t.mean_pct_mo, 3), "rebuilt_mean_pct_mo": round(s.mean() * 100, 3),
                           "grid_nw_t": round(t.nw_t, 2), "rebuilt_nw_t": round(dd.nw_t(s, 6), 2),
                           "grid_n": int(t.n), "rebuilt_n": len(s)})
        pd.DataFrame(part_a).to_csv(OUT / "grid_part_a_rebuilt.csv", index=False)
        print(pd.DataFrame(part_a).to_string(index=False), "\n")
        ic = g.dropna(subset=["Turnover", "Fwd_Ret_1M"]).groupby("Date").filter(lambda x: len(x) >= 20).groupby("Date").apply(
            lambda x: x.Turnover.corr(x.Fwd_Ret_1M, method="spearman"))
        rows.append({"step": "IC", "change": f"grid panel: mean Spearman IC x pred_sign (grid file: {grid.mean_IC:.4f})",
                     "mean_pct_mo": round(-ic.mean(), 4), "nw_t": round(dd.nw_t(-ic, 6), 2), "months": len(ic),
                     "note": "IC, not a return; the grid's IC column is signed by the predicted sign"})

    p = dd.load_panel()  # broad panel, WRDS June-snapshot members, Fwd = next calendar month
    v = dd.load_daily_volume().drop(columns="dv_sum")
    p = p.merge(v, on=["SecID", "Date"], how="left")
    cap = p.MKT_CAP * 1e6  # MKT_CAP = cshoc x unadjusted prccd, SGD millions
    p["tu_grid"] = 21 * p.dv_mean / cap          # the grid's definition
    p["tu_last_unadj"] = p.vol_last * p.prc_last / cap  # last day only, consistent prices
    p["tu_month_adj"] = p.vol_sum * p.PX_ADJ / cap      # whole month, split-adjusted price on raw volume
    p["adj_ratio"] = p.PX_ADJ / p.prc_last              # 1 / ajexdi: below 1 if a later split or bonus issue exists
    both = p.PX_VOLUME.notna() & p.vol_last.notna()
    assert np.allclose(p.PX_VOLUME[both], p.vol_last[both]), "PX_VOLUME is not the last day's share volume"
    p["tu_nb"] = p.PX_VOLUME * p.PX_ADJ / cap           # notebook 01's measure before the fix
    p["tu_month"] = p.dv_sum / cap                       # traded value over the whole month (devdata now)
    assert np.allclose(p.tu_month[p.Turnover.notna()], p.Turnover.dropna())
    m = p[p.member]
    m95 = m[m.Date >= "1995-01-01"]
    b = dict(fwd="Fwd", sign=1)
    rows += [row("4", "broad panel + notebook universe and returns, grid definition rebuilt from daily data, "
                 "formations from 1995-01", decile_ls(m95, "tu_grid", **b)),
             row("5", "same, formations from 1994-12 (notebook window)", decile_ls(m, "tu_grid", **b)),
             row("6", "numerator: last trading day's share volume x unadjusted close", decile_ls(m, "tu_last_unadj", **b)),
             row("7", "price: split-adjusted PX_ADJ on unadjusted volume = notebook 01's Turnover before the fix",
                 decile_ls(m, "tu_nb", **b), "notebook 01 showed -1.44, t -3.83")]

    # one choice at a time from the corrected whole-month measure
    alt = [row("A", "whole-month traded value / mcap (corrected measure)", decile_ls(m, "tu_month", **b)),
           row("B", "whole-month volume x PX_ADJ / mcap (price-adjustment mismatch only)", decile_ls(m, "tu_month_adj", **b)),
           row("C", "last-day volume x unadjusted close / mcap (single day only)", decile_ls(m, "tu_last_unadj", **b)),
           row("D", "last-day volume x PX_ADJ / mcap (both = notebook)", decile_ls(m, "tu_nb", **b)),
           row("E", "sort on PX_ADJ / unadjusted close alone (the adjustment factor)", decile_ls(m, "adj_ratio", **b))]

    # robustness of the notebook measure and of the corrected one (high minus low, gross)
    p["Fwd2"] = p.groupby("SecID").Fwd.shift(-1)  # return two months after formation; NaN past 2019-12
    p.loc[p.Date + pd.offsets.MonthEnd(2) >= dd.START, "Fwd2"] = np.nan
    m = p[p.member].copy()
    m["cap_tercile"] = m.groupby("Date").MKT_CAP.transform(lambda s: pd.qcut(s.rank(method="first"), 3, labels=False))
    rob = []
    for sig, lab in (("tu_nb", "notebook"), ("tu_month", "whole-month")):
        rob += [row(f"{lab}", "decile, equal weight (baseline)", decile_ls(m, sig, **b)),
                row(f"{lab}", "quintiles", decile_ls(m, sig, n=5, **b)),
                row(f"{lab}", "market-cap weight", decile_ls(m, sig, weight="MKT_CAP", **b)),
                row(f"{lab}", "drop the smallest third by market cap", decile_ls(m[m.cap_tercile > 0], sig, **b)),
                row(f"{lab}", "skip a month (return in month t+2)", decile_ls(m, sig, fwd="Fwd2", sign=1))]
        for ctrl, clab in ((["Return_1M"], "last-month return"), (["Amihud", "LogMktCap"], "Amihud and size"),
                           (["Return_1M", "Amihud", "LogMktCap"], "all three")):
            mu, t, n = fm_slope(m, sig, ctrl)
            rob.append({"step": lab, "change": f"Fama-MacBeth slope on turnover rank, controls: {clab}",
                        "mean_pct_mo": round(mu, 3), "nw_t": round(t, 2), "months": n,
                        "note": "slope = return gap from lowest to highest rank, %/mo"})

    # composition: how often the two measures put a stock in a different extreme decile
    def top_bottom(s):
        return np.ceil(s.rank(method="first") / len(s) * 10)
    c = m.dropna(subset=["tu_nb", "tu_month", "Fwd"]).copy()
    c = c[c.groupby("Date").SecID.transform("size") >= 20]
    c["d_nb"] = c.groupby("Date").tu_nb.transform(top_bottom)
    c["d_mo"] = c.groupby("Date").tu_month.transform(top_bottom)
    rho = c.groupby("Date")[["tu_nb", "tu_month"]].corr(method="spearman").xs("tu_nb", level=1).tu_month
    comp = pd.DataFrame([
        {"stat": "mean monthly Spearman rank correlation, notebook vs whole-month turnover", "value": round(rho.mean(), 3)},
        {"stat": "share of notebook top-decile names also in whole-month top decile",
         "value": round(((c.d_nb == 10) & (c.d_mo == 10)).sum() / (c.d_nb == 10).sum(), 3)},
        {"stat": "share of notebook bottom-decile names also in whole-month bottom decile",
         "value": round(((c.d_nb == 1) & (c.d_mo == 1)).sum() / (c.d_nb == 1).sum(), 3)},
        {"stat": "share of member-months with PX_ADJ / close below 0.99 (a later split or bonus issue)",
         "value": round((c.adj_ratio < 0.99).mean(), 3)},
        {"stat": "share of 2019-12 member rows with PX_ADJ / close off 1 by over 1% (corporate actions after 2019)",
         "value": round((np.abs(m.loc[m.Date == dd.DEV_END, "adj_ratio"] - 1) > 0.01).mean(), 3)}])
    grp = pd.cut(m.adj_ratio, [0, 0.99, 1.01, np.inf], labels=["below 0.99 (later split or bonus issue)",
                                                             "0.99 to 1.01", "above 1.01 (later consolidation)"])
    for k, f in m.groupby(grp, observed=True).Fwd:
        comp.loc[len(comp)] = [f"mean next-month return %, member-months with PX_ADJ / close {k}", round(f.mean() * 100, 3)]
    # what the panel's Amihud field is: log elasticities on its candidate inputs
    with np.errstate(divide="ignore"):
        x = np.log(pd.DataFrame({"Amihud": p.Amihud, "abs_ret": p.Return_1M.abs(), "vol_last": p.vol_last,
                                 "vol_sum": p.vol_sum, "close": p.prc_last, "adj_ratio": p.adj_ratio}))
    x = x.replace([np.inf, -np.inf], np.nan).dropna()
    el = sm.OLS(x.Amihud, sm.add_constant(x.drop(columns="Amihud"))).fit().params.drop("const")
    comp = pd.concat([comp, pd.DataFrame({"stat": "panel Amihud: log elasticity on " + el.index, "value": el.round(3).values})])

    steps = pd.DataFrame(rows)
    steps.to_csv(OUT / "steps.csv", index=False)
    pd.DataFrame(alt).to_csv(OUT / "one_at_a_time.csv", index=False)
    pd.DataFrame(rob).to_csv(OUT / "robustness.csv", index=False)
    comp.to_csv(OUT / "composition.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_colwidth", 95):
        for t in (steps, pd.DataFrame(alt), pd.DataFrame(rob), comp):
            print(t.to_string(index=False), "\n")


if __name__ == "__main__":
    main()
