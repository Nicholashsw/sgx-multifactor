# Interactive research notebooks

Three [marimo](https://marimo.io) notebooks that let you move the assumptions behind the SGX results and see what
changes. They reuse the repository's code (`code/holdout.py`, `code/resmom_compare.py`, `code/weights.py`,
`code/residuals.py`) and read committed results from `results/`. They add no new claims to the report.

| Notebook | Question | Interactive parts |
|---|---|---|
| `01_factor_construction.py` | How are momentum, size and turnover sorts built on a universe of 97 to 289 stocks, and how much do the choices matter? | bucket count, rebalance interval, weights; 40-cell specification surface; double sorts; concentration |
| `02_costs_constraints_tradeoffs.py` | What do spreads and borrow fees do to the books, and how many tests stand behind the results? | half-spread multiplier and fee switch on six development books; brushing over the 48 composite variants of the 65-test grid; Bonferroni bar against number of tests |
| `03_robustness_regimes.py` | Does the development result hold across sub-periods and market states? What did the one confirmatory hold-out say? | series, split year, rolling window; regime table; the residual momentum hold-out shown read-only |

Each notebook answers the eight questions of the brief (mechanism, prior, changing assumptions, why, evidence,
limitations, update, next) with numbers computed in the notebook, and ends with an interview-defence box.

## Run

```bash
pip install marimo altair pandas numpy scipy statsmodels pyarrow ta==0.11.0   # or: uv run --with ... ; deps are in each file's header
marimo edit notebooks/interactive/01_factor_construction.py                    # interactive
marimo export html --no-include-code notebooks/interactive/01_factor_construction.py -o out.html   # static, headless
python -m pytest -q tests/test_interactive_holdout.py                          # the guard's tests, no data needed
```

Data modes:

- **With licensed data.** The loader reads `DATA_DIR` (default `~/datasets`, the same variable as `config.py`), and
  the repository's `code/` modules need the local, git-excluded `config.py` at the repository root. Notebook 02
  takes about 100 s to export (it rebuilds twelve development books, four of them HRP); 01 and 03 take 10 to 25 s.
- **Without licensed data**, or with `SGX_NOTEBOOK_NO_DATA=1`, every notebook still runs. Sections that need the
  panels are left blank and the committed aggregates in `results/` are shown. Notebook 03 then uses the committed
  development slices of `waterfall_monthly_traded.csv` and `sti_core_returns.csv`.

Static exports (with data, code hidden) are in `html/`. Screenshots are in `docs/interactive/`.

## Research integrity rules

1. **One hold-out boundary, enforced in code.** `devdata.py` is the only way the notebooks read data. Every loader
   cuts rows at `HOLDOUT_START = 2020-01-01`, imported from `code/holdout.py`, and raises `HoldoutError` if a caller
   asks for a date on or after it. Monthly returns are indexed by holding month, so the last development formation
   (2019-12) has no return: its return would be January 2020. Each notebook also asserts at load time that nothing on
   or after 2020-01-01 is present. `tests/test_interactive_holdout.py` checks the guard and checks that the
   notebooks never call `resmom_compare` with `final=True`, never load the A3-cost engine and never read files directly.
2. **Hold-out boundaries in this repository** (from the pre-registrations):

   | Study | Development | Hold-out | Status |
   |---|---|---|---|
   | Residual momentum (`results/resmom/PREREG.md`) | holding months 2003-01 to 2019-12 | 2020-01 to 2026-06 | Run once (9e86f96), failed the rule; diagnostic 4346920. Spent. |
   | Cen A2 (`results/cen_replication/PREREG.md`) | 2003-01 to 2019-12 | 2020-01 to 2026-06 | Run once (49b6542). Spent. |
   | Cen A3-cost | 2003-01 to 2019-12 | 2020-01 to 2026-06 | **Queued, not run.** Never loaded, computed, shown or tuned against here. |
   | News layer (`results/news_text/PREREG.md`) | 2003-01 to 2019-12 | 2020-01 to 2026-06 | Run once. Spent. |
   | 65-test grid (`REPORT_FINAL.md` section 7) | 1995-01 to 2019-12 | 2020 onward | Untouched (no result file). |
   | Kalman (`results/kalman/PREREG.md`) | before 2019-12 | 2019-12-01 onward | Run once. Not loaded by these notebooks. |

3. **Blocked files.** `devdata.committed()` refuses `a3_holdout.csv` (should it ever appear), `a2_holdout*.csv` and
   `drift_holdout*.csv`: the A2 hold-out holds the 2020+ returns of the same signals A3-cost uses. The only hold-out
   result shown is `results/resmom/comparison_final.csv`, through `confirmatory_resmom()`, as a read-only table.
4. **Labels.** Every section is labelled. **EXPLORATORY**: development data, may be tuned, generates hypotheses.
   **CONFIRMATORY**: pre-registered, scored once, shown as recorded (only the residual momentum hold-out). Notebook 02
   also shows **COMMITTED, DISPLAY ONLY** tables: published full-sample aggregates of the frozen strategy (2003 to 2026),
   not recomputed and not tuned. Exploring the residual momentum hold-out further is post hoc and cannot support a
   new claim; notebook 03 has no controls on it.
5. **Licensed data stays local.** Nothing the notebooks read from `DATA_DIR` is written to the repository. The HTML
   exports contain only aggregates and strategy-level monthly series of the kind `results/verified/` already commits
   (bucket means, Sharpe ratios, effective N, long-short returns), never stock-level rows.
6. **Reproduced numbers.** The notebooks assert, and stop if they differ:
   - README: the 65-test grid has 24 of 65 tests above |t| = 1.96, one above 3.0, none surviving BHY (notebook 03);
     the reference Table I's best |t| is 2.767 against the 9-test Bonferroni bar of 2.77, 0 of 9 pass (notebook 03).
   - `results/resmom/comparison_dev.csv`: all six cells (gross return and net Sharpe) rebuilt from the raw panels
     with the repository's engine (notebook 02), and the equal-weight net Sharpe of both signals (notebook 03).
   - `results/resmom/PREREG.md`: the hold-out verdict, 3 of 3 schemes in development and 0 of 3 in the hold-out (notebook 03).
   The full-sample waterfall numbers (1.661% gross, t = 5.13) include 2020 to 2026 and are not recomputed.

## Visualisation choices

| Element | Tried | Kept | Why |
|---|---|---|---|
| Specification surface (01, 40 cells of buckets x rebalance) | wigglystuff `HeatmapSelect`; Altair heatmap with `selection_point` via `mo.ui.altair_chart` | Altair | `HeatmapSelect` is built for dense parameter grids: on 8 x 5 cells it showed no values, its y axis ran 0 to 4 instead of the rebalance months, and the row order was flipped. The Altair grid prints each Sharpe in its cell, labels both axes in real units, and a click still drives the comparison chart. |
| Trade-off explorer (02, 48 composite variants) | wigglystuff `ParallelCoordinates` (HiPlot); plotly `Parcoords`; Altair scatter (Sharpe vs turnover) brushed into a t-statistic histogram | Altair | Both parallel-coordinate views had five two-level categorical axes, so 48 lines crossed into a band with no readable pattern; HiPlot also added a `uid` axis and reordered axes. The scatter shows the trade-off directly (long-short books trade about twice as much for a similar gross Sharpe) and the histogram puts the brushed variants against t = 1.96 and 3.0. |
| Cost sensitivity (02) | Recomputing each book at every slider step; computing at m = 0 and m = 1 and interpolating | Interpolation | Spread cost is linear in the multiplier, so two runs per book give every m exactly; a direct run at m = 0.5 is asserted against it. Recomputing HRP books took about 6 s each per step. |
| Rolling Sharpe, regimes (03) | `mo.ui.slider` and dropdowns with Altair | Kept | A dropdown for the split year (a slider printed "2,008"). A grey band at the 95% noise level makes "inside the band is noise" visible. |
| Grid table at the top of 01 (8 columns, 14 rows) | collapsed `mo.accordion`; a 4-column table whose first column says the direction in words ("low TURNOVER minus high") | 4-column table, moved below the sorts | The accordion hid the one thing a reader must see: the grid's rows are signed by the predicted direction and net of 25 bp. Misreading that sign started the turnover confusion. Moving it down puts definitions and the universe chart first. |
| Cost sweep (02), six books | one chart with colour = signal and dash = weighting; two panels (plain, residual) with colour = weighting | Two panels | In one chart six crossing lines with three dash styles were hard to match to the legend and the in-chart note overlapped the lines. The panels show the point at a glance: residual momentum crosses zero later than plain in every weighting. The break-even column was cut off the table; it is now the second column. |
| Sub-periods (03) | bar chart of sub-period means with ±2 NW SE; growth-of-1 line with shaded sub-periods and the split year as a dashed rule | Growth line | The bar chart was dominated by the 2008-2009 bar (-6.29% a month, NW t -1.70, so an SE near 3.7%) and squeezed the other three to slivers. The growth line shows where the money was lost (2009) and moves the split rule with the dropdown. The table keeps the numbers. |
| Regime bars (03) | bars only; bars with "months, t" labels | Labelled bars | Without labels a 36-month state looked as solid as a 148-month one. |

Live review (2026-11-29, `marimo run` in headless Chromium, controls moved, brushes dragged): what a first-time
reader would trip on, and what changed.

- 01: a 14-row table before any picture; the grid's sign convention unexplained; the bucket axis read 1, 10, 2, 3 at
  n = 10 (string sort, now numeric); "Amihud illiquidity" labelled a field that is a one-day share-volume ratio; the
  "what to notice" line was missing under the sort chart.
- 02: the cost chart never appeared in `marimo run` because `ta` was missing from the environment (run mode hides
  the error; the README install line already lists `ta`); the section-2 text called the grid "gross" when it is net
  of 25 bp; the committed table was shown twice (now folded when the live table reproduces it).
- 03: the sub-period bar chart (above); the confirmatory table's last column was cut off (shorter names).
- Every slider, dropdown, switch and the 02 brush were moved live and changed their charts.

A marimo quirk found on the way: an Altair chart with a selection, wrapped in `mo.ui.altair_chart`, rendered an empty
scatter when the data frame still carried all-NaN and boolean columns that the chart did not use. Passing only the
plotted columns fixed it.

## Limitations of the notebooks themselves

- `01` builds turnover from the month's traded value in Compustat Security Daily. An earlier version used the
  panel's `PX_VOLUME` (one day) times `PX_ADJ` (a split-adjusted price that carries later corporate actions), which
  produced a spurious t = -3.83; `docs/turnover_discrepancy.md` walks from the grid's t = -0.72 to that number one
  choice at a time (`turnover_discrepancy.py`). The panel's `Amihud` field is a one-day share-volume ratio.
- The 65-test grid's part A can be rebuilt approximately from its original panel (`turnover_discrepancy.py` with
  `SGX_GRID_PANEL`); the rest of the grid and the committed full-sample tables are shown as committed.
- The US rates regime in `03` uses the FRED fed funds file in `DATA_DIR` and appears only with local data.
