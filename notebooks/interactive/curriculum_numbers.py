"""Every number quoted in docs/curriculum.md, computed from committed results and (where marked) the
development panel. Writes results/curriculum/numbers.csv (aggregates only).

Run:  python notebooks/interactive/curriculum_numbers.py
Without licensed data the panel rows (lesson 1) are skipped; everything else uses committed files.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import integrate, stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
import devdata as dd  # noqa: E402

rows = []


def put(lesson, key, value, source):
    rows.append({"lesson": lesson, "key": key, "value": value, "source": source})


def bonferroni_bar(m):
    """Two-sided 5% Bonferroni bar on |t| for m tests."""
    return stats.norm.ppf(1 - 0.025 / m)


def expected_max_abs_t(m):
    """E[max of m independent |N(0,1)|] = integral of 1 - (2 Phi(x) - 1)^m over x > 0."""
    return integrate.quad(lambda x: 1 - (2 * stats.norm.cdf(x) - 1) ** m, 0, np.inf)[0]


# Lesson 1: a thin market (development panel, needs DATA_DIR)
if dd.have_data():
    from turnover_discrepancy import decile_ls
    p = dd.load_panel()
    m = p[p.member]
    n = m.dropna(subset=["MOM_12_1", "Fwd"]).groupby("Date").size()
    # 2019-12 drops out by itself: its next-month return would be January 2020, so Fwd is empty
    put(1, "members per month, median", int(n.median()), "devdata.load_panel")
    put(1, "members per month, min", int(n.min()), "devdata.load_panel")
    put(1, "members per month, max", int(n.max()), "devdata.load_panel")
    put(1, "names per decile, min", int(n.min() // 10), "devdata.load_panel")
    put(1, "names per decile, max", int(n.max() // 10), "devdata.load_panel")
    for k in (3, 5, 10):
        s = decile_ls(m, "MOM_12_1", "Fwd", n=k)
        put(1, f"momentum top minus bottom, {k} buckets, %/mo", round(s.mean() * 100, 2), "devdata.load_panel, gross, EW")
        put(1, f"momentum top minus bottom, {k} buckets, NW t", round(dd.nw_t(s), 2), "devdata.load_panel, gross, EW")

_spec = dd.committed("verified/spec_results_N65.csv").set_index("test")
put(1, "grid decile momentum, net of 25 bp, NW t", round(_spec.loc["single:MOM_12_1", "nw_t"], 2), "spec_results_N65.csv")

# Lesson 2: survivorship runs backwards
t2 = dd.committed("verified/canonical_table2.csv").set_index(["Universe", "Leg"])
put(2, "broad L/S alpha t, survivor-only", t2.loc[("Survivor-only", "LS"), "Alpha_t"], "canonical_table2.csv")
put(2, "broad L/S alpha t, point-in-time", t2.loc[("Point-in-time", "LS"), "Alpha_t"], "canonical_table2.csv")
put(2, "broad L/S alpha %/mo, survivor-only", t2.loc[("Survivor-only", "LS"), "Alpha%mo"], "canonical_table2.csv")
put(2, "broad L/S alpha %/mo, point-in-time", t2.loc[("Point-in-time", "LS"), "Alpha%mo"], "canonical_table2.csv")
sv = dd.committed("verified/survivorship_summary_final.csv").set_index("Run")
put(2, "blue-chip long Sharpe, survivor-only", sv.loc["A  Survivor-only  [Long]", "Sharpe"], "survivorship_summary_final.csv")
put(2, "blue-chip long Sharpe, PIT quarterly", sv.loc["C  PIT quarterly  [Long]", "Sharpe"], "survivorship_summary_final.csv")
c10 = dd.committed("verified/code10/code10_sensitivity.csv")
put(2, "delisting bias pp/yr, baseline", c10.bias_pp_yr.iloc[0], "code10/code10_sensitivity.csv")
after = c10[c10.stage == "after"].bias_pp_yr
put(2, "delisting bias pp/yr, bracket after adjudication, low", after.min(), "code10/code10_sensitivity.csv")
put(2, "delisting bias pp/yr, bracket after adjudication, high", after.max(), "code10/code10_sensitivity.csv")
cc = dd.committed("verified/code10/code10_category_counts.csv")
put(2, "code-10 exits matched to a completed SDC takeout", int(cc.loc[cc.category.str.startswith("takeout"), "n"].sum()),
    "code10/code10_category_counts.csv")
put(2, "code-10 exits in the worksheet", int(cc.n.sum()), "code10/code10_category_counts.csv")

# Lessons 3 and 4: the cost waterfall and the short leg
w = dd.committed("verified/waterfall_schemes_traded_days.csv")
w = w[w.Score == "Composite"].set_index(["Book", "Costing", "Stage"])
ls = {k: w.loc[("Long-short", c, k)] for k, c in [("1. Gross signal", "Every month"),
                                                   ("2. + spreads on traded names", "Traded"),
                                                   ("3. + Markit borrow availability screen", "Traded"),
                                                   ("4. + Markit borrow fee", "Traded")]}
for k, r in ls.items():
    put(3, f"waterfall {k}, %/mo", r["Alpha%mo"], "waterfall_schemes_traded_days.csv")
    put(3, f"waterfall {k}, t", r["t"], "waterfall_schemes_traded_days.csv")
g, s2, s3, s4 = (r["Alpha%mo"] for r in ls.values())
tau = ls["1. Gross signal"]["Turnover"]
put(3, "one-way turnover per leg per month", tau, "waterfall_schemes_traded_days.csv")
put(3, "spread cost %/mo (gross minus stage 2)", round(g - s2, 3), "waterfall_schemes_traded_days.csv")
put(3, "availability cost %/mo (stage 2 minus 3)", round(s2 - s3, 3), "waterfall_schemes_traded_days.csv")
put(3, "fee cost %/mo (stage 3 minus 4)", round(s3 - s4, 3), "waterfall_schemes_traded_days.csv")
put(3, "spread share of total cost", round((g - s2) / (g - s4), 3), "waterfall_schemes_traded_days.csv")
put(3, "implied average half-spread on names traded, bp = spread cost / (4 x turnover)",
    round((g - s2) / (4 * tau) * 100, 1), "waterfall_schemes_traded_days.csv")
put(3, "break-even half-spread, bp = gross / (4 x turnover)", round(g / (4 * tau) * 100, 1), "waterfall_schemes_traded_days.csv")
lo_g = w.loc[("Long-only", "Every month", "Long-only gross")]
lo_s = w.loc[("Long-only", "Traded", "Long-only + spreads on traded names")]
put(4, "long-only gross %/mo", lo_g["Alpha%mo"], "waterfall_schemes_traded_days.csv")
put(4, "long-only gross t", lo_g["t"], "waterfall_schemes_traded_days.csv")
put(4, "long-only after spreads %/mo", lo_s["Alpha%mo"], "waterfall_schemes_traded_days.csv")
put(4, "long-only after spreads t", lo_s["t"], "waterfall_schemes_traded_days.csv")
put(4, "long-short gross minus long-only gross, %/mo", round(g - lo_g["Alpha%mo"], 3), "waterfall_schemes_traded_days.csv")

# Lesson 5: multiple testing
spec = dd.committed("verified/spec_results_N65.csv")
put(5, "grid tests", len(spec), "spec_results_N65.csv")
put(5, "grid tests with |t| > 1.96", int((spec.nw_t.abs() > 1.96).sum()), "spec_results_N65.csv")
put(5, "grid tests with |t| > 3.0", int((spec.nw_t.abs() > 3.0).sum()), "spec_results_N65.csv")
put(5, "grid largest |t|", round(spec.nw_t.abs().max(), 3), "spec_results_N65.csv")
put(5, "grid tests passing BHY at 5%", int((spec.p_BHY < 0.05).sum()), "spec_results_N65.csv")
put(5, "grid smallest BHY-adjusted p", round(spec.p_BHY.min(), 3), "spec_results_N65.csv")
put(5, "grid largest deflated-Sharpe probability", round(spec.deflated_SR_prob.max(), 2), "spec_results_N65.csv")
put(5, "Bonferroni bar, 65 tests", round(bonferroni_bar(65), 2), "scipy")
put(5, "expected largest |t| of 65 independent null tests", round(expected_max_abs_t(65), 2), "scipy")
k = (dd.RESULTS / "kalman" / "test_count.txt").read_text()
fam = {"grid": 65, "price-signal": len(dd.committed("verified/multiple_testing.csv")),
       "A1": len(dd.committed("cen_replication/a1_replication.csv")),
       "A2": len(dd.committed("cen_replication/a2_dev.csv")),
       "A3-cost": int(dd.committed("cen_replication/a3_dev.csv").test.sum()), "resmom": 6,
       "news": len(dd.committed("news_text/drift_dev.csv")),
       "kalman": int([x for x in k.splitlines() if x.startswith("total:")][0].split()[1])}
total = sum(fam.values())
put(5, "registered tests across the repository's result files", total, "as notebook 02 section 3")
put(5, "Bonferroni bar, all registered tests", round(bonferroni_bar(total), 2), "scipy")

# Lesson 6: hold-out discipline (the residual momentum hold-out is read as recorded, display only)
dev = dd.committed("resmom/comparison_dev.csv").set_index(["signal", "weights"])
hold = dd.confirmatory_resmom().set_index(["signal", "weights"])
for lab, t in (("development", dev), ("hold-out", hold)):
    wins = sum(t.loc[("residual_momentum", s), "net_sharpe"] > t.loc[("momentum_12_1", s), "net_sharpe"]
               for s in ("equal", "inverse_vol", "hrp"))
    put(6, f"schemes where residual beats plain, {lab}", int(wins), f"resmom/comparison_{'dev' if lab == 'development' else 'final'}.csv")
    put(6, f"plain momentum equal-weight net Sharpe, {lab}", t.loc[("momentum_12_1", "equal"), "net_sharpe"],
        f"resmom/comparison_{'dev' if lab == 'development' else 'final'}.csv")

# Lesson 7: the turnover case study
st = dd.committed("turnover_discrepancy/steps.csv").astype({"step": str}).set_index("step")
for s in ("0", "3", "6", "7"):
    put(7, f"turnover step {s}, NW t", st.loc[s, "nw_t"], "turnover_discrepancy/steps.csv")
oa = dd.committed("turnover_discrepancy/one_at_a_time.csv").set_index("step")
for s in ("A", "B", "E"):
    put(7, f"turnover measure {s}, NW t", oa.loc[s, "nw_t"], "turnover_discrepancy/one_at_a_time.csv")

out = pd.DataFrame(rows)
(dd.RESULTS / "curriculum").mkdir(exist_ok=True)
out.to_csv(dd.RESULTS / "curriculum" / "numbers.csv", index=False)
with pd.option_context("display.width", 200, "display.max_colwidth", 90, "display.max_rows", 200):
    print(out.to_string(index=False))
