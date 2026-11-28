# Turnover: why notebook 01 and the 65-test grid disagree

**Status: EXPLORATORY, development window only** (formation months up to 2019-11, holding months up to
2019-12). Nothing here reads, computes on or shows a date on or after 2020-01-01. The 65-test grid's 2020+
hold-out is untouched.

Script: `notebooks/interactive/turnover_discrepancy.py`. Outputs (aggregates only):
`results/turnover_discrepancy/steps.csv`, `one_at_a_time.csv`, `robustness.csv`, `composition.csv`,
`grid_part_a_rebuilt.csv`. Every number below comes from one of those files.

## The short answer

1. The two numbers measure different things. The grid's `single:TURNOVER` (−0.317%/mo, t = −0.72) is
   **long low-turnover minus short high-turnover, net of 25 bp one-way costs**. Notebook 01's −1.44%/mo
   (t = −3.83) was **high minus low, gross**. On the same direction and gross, the grid's construction gives
   −0.075%/mo, t = −0.17.
2. Almost all of the remaining gap is one formula. Notebook 01 built turnover as
   `PX_VOLUME × PX_ADJ / MKT_CAP`. `PX_VOLUME` is the share volume of the **last trading day** of the month,
   not the month. `PX_ADJ` is the close divided by Compustat's adjustment factor `ajexdi`, and that factor is
   set relative to the date the data were downloaded. So a stock that splits or issues bonus shares **later**
   gets a lower `PX_ADJ` today, and so a lower "turnover". That is look-ahead.
3. The look-ahead alone predicts returns strongly. Sorting on `PX_ADJ / close` by itself gives −1.99%/mo,
   t = −6.77. Member-months whose price is later adjusted down (splits, bonus issues) earn 1.00% the next
   month; those later adjusted up (share consolidations) earn −0.59%.
4. With a clean measure (the month's traded value over market cap) the turnover spread is +0.08%/mo,
   t = 0.17. No variant reaches |t| = 2 (the largest is skip-a-month, t = −1.89).
5. Verdict: the strong result was an artefact of future information in the price adjustment. It was not a
   liquidity or microstructure effect and it is not a finding. Notebook 01 now uses the clean measure
   (`devdata.load_panel`).

## How the grid's construction was found

The grid's code is not in this repository, on any local branch (`git grep` over all of them for
`spec_results`, `single:TURNOVER`, `pred_sign`, `passes_reality_check`), or in the original project folder.
What survives is the original folder's `PRE_REGISTRATION.md` (sections 4 and 6) and the grid's panel,
`sgp_panel_monthly.csv`. Rebuilding from the panel with the pre-registered rules reproduces the published
part-A rows closely, which pins down the choices:

| Test | Grid %/mo | Rebuilt %/mo | Grid t | Rebuilt t | Grid months | Rebuilt months |
|---|---|---|---|---|---|---|
| MOM_12_1 | 1.050 | 1.039 | 1.76 | 1.74 | 300 | 299 |
| MOM_6_1 | 0.957 | 0.889 | 1.61 | 1.50 | 300 | 299 |
| BM | 0.769 | 0.744 | 1.70 | 1.64 | 300 | 299 |
| DY | 0.838 | 0.859 | 2.84 | 3.08 | 300 | 299 |
| ROE | 0.682 | 0.729 | 2.06 | 2.15 | 300 | 299 |
| SIZE | −0.246 | −0.214 | −0.57 | −0.50 | 300 | 299 |
| TURNOVER | −0.317 | −0.313 | −0.72 | −0.71 | 289 | 288 |
| AMIHUD | −0.627 | −0.519 | −2.38 | −1.96 | 289 | 288 |

Source: `grid_part_a_rebuilt.csv`. The rebuild has one month fewer: it stops at formation 2019-11, and the
grid's code is not available to say which extra month it had. The grid's signed turnover IC is also
reproduced (0.014 against 0.0143 in the grid file, `steps.csv` row IC). The residual differences are small and
probably come from how the grid measured each leg's turnover for the cost charge.

## The two constructions

| Choice | Grid `single:TURNOVER` | Notebook 01 before the fix |
|---|---|---|
| Panel | `sgp_panel_monthly.csv` (Compustat Global; original folder, not in DATA_DIR) | `derived_sgx_broad_panel_m_1991_2026.csv` |
| Universe | `InIndex`: WRDS World Index constituents, June snapshot | `members_fn`: the same WRDS June snapshots |
| Turnover | 21 × mean daily traded value (close × shares traded) / market cap | last day's shares traded × `PX_ADJ` / market cap |
| Direction | score = −turnover (pre-registered sign −1); top minus bottom decile of the score = low minus high | top minus bottom decile of turnover = high minus low |
| Costs | 25 bp one-way on each leg's name turnover (pre-registration section 6) | gross |
| Buckets, weights, rebalance | deciles, equal weight, monthly | the same |
| Formation lag | signal at month-end t, return in month t+1 | the same |
| Sample | 1995 onward; turnover missing for most of 1995, so 289 months | formations 1994-12 to 2019-11, 284 months with data |
| Winsorisation | none (raw returns reproduce the grid) | none |
| Newey-West lags | 6 | 6 |

The grid's `mean_IC` column is the raw IC times the predicted sign, so for turnover a positive IC in the file
means high turnover did slightly *better*, against the prediction.

## Walking from one to the other, one choice at a time

High minus low means the top turnover decile minus the bottom one. Source: `steps.csv`.

| Step | Change from the row above | %/mo | NW t | Months |
|---|---|---|---|---|
| 0 | Grid as published: low minus high, net of 25 bp | −0.317 | −0.72 | 289 |
| 1 | Rebuilt on the grid's panel | −0.313 | −0.71 | 288 |
| 2 | Gross of costs | +0.067 | +0.15 | 288 |
| 3 | Flip to high minus low | −0.075 | −0.17 | 288 |
| 4 | Broad panel, notebook universe and returns; grid definition rebuilt from Compustat daily data | −0.074 | −0.17 | 288 |
| 5 | Start formations at 1994-12 (notebook window) | −0.074 | −0.17 | 288 |
| 6 | Numerator: last day's share volume × unadjusted close | −0.317 | −0.86 | 288 |
| 7 | Price: `PX_ADJ` instead of the unadjusted close (= notebook 01) | −1.441 | −3.83 | 284 |

Steps 1 to 5 move t by at most 0.9, and most of that is the sign flip and the cost charge. Step 6 (one day of
volume instead of a month) moves t by 0.7. Step 7 (the price adjustment) moves t by 3.0.

Changing one choice at a time from the clean measure tells the same story (`one_at_a_time.csv`):

| Turnover measure | %/mo | NW t |
|---|---|---|
| A. Month's traded value / market cap (clean) | +0.076 | 0.17 |
| B. Month's share volume × `PX_ADJ` / market cap (adjustment only) | −1.210 | −3.03 |
| C. Last day's volume × unadjusted close / market cap (single day only) | −0.317 | −0.86 |
| D. Last day's volume × `PX_ADJ` / market cap (both, the old notebook) | −1.441 | −3.83 |
| E. `PX_ADJ / close` alone, no volume at all | −1.985 | −6.77 |

The adjustment alone (B) produces almost the whole effect; the single-day numerator alone (C) does not.

## Why the adjustment factor predicts returns

`ajexdi` steps at each split, bonus issue or consolidation, and Compustat normalises the series to the most
recent data in the download (the factor is 1 there, and earlier values carry every later event). At any earlier date, `PX_ADJ / close = 1 / ajexdi` differs from 1 only if
the share count is adjusted at some point *after* that date. So the ratio says whether the firm will split
(usually after its price has risen) or consolidate (usually a falling penny stock) in the future.

- 29.5% of member-months have `PX_ADJ / close` below 0.99 (`composition.csv`).
- Next-month return by group: below 0.99, 0.998%; 0.99 to 1.01, 0.507%; above 1.01, −0.591%.
- 12.8% of the 2019-12 member rows have a ratio more than 1% away from 1. Those adjustments come from
  corporate actions after 2019, so the old notebook measure carried a small amount of hold-out-period
  information (corporate-action dates, not returns) into development sorts. The fix removes it.

Dividing true turnover by `ajexdi` pushes future splitters toward the low-turnover decile and future
consolidators toward the high one. Since future splitters earn more and consolidators less, high minus low
comes out strongly negative. The two measures still agree broadly on who trades a lot (mean monthly rank
correlation 0.777), but only about half the names in each extreme decile are the same (0.483 in the top
decile, 0.500 in the bottom).

## Is anything left? Robustness of both measures

Source: `robustness.csv`. High minus low, gross, development.

| Variant | Old notebook measure %/mo (t) | Clean measure %/mo (t) |
|---|---|---|
| Decile, equal weight | −1.441 (−3.83) | +0.076 (0.17) |
| Quintiles | −0.624 (−1.99) | −0.045 (−0.14) |
| Market-cap weight | −0.969 (−2.03) | −0.533 (−1.15) |
| Drop the smallest third by market cap | −1.050 (−2.66) | −0.099 (−0.21) |
| Skip a month (return in t+2) | −1.274 (−3.45) | −0.682 (−1.89) |
| Fama-MacBeth slope, control: last-month return | −0.891 (−2.88) | −0.133 (−0.37) |
| Fama-MacBeth slope, controls: Amihud and size | −0.463 (−0.93) | +0.358 (0.68) |
| Fama-MacBeth slope, controls: all three | −1.224 (−2.73) | −0.032 (−0.07) |

The Fama-MacBeth slope is on the cross-sectional rank of turnover (0 to 1), so it reads as the return gap from
the lowest to the highest rank, in %/mo.

Reading:
- The clean measure shows nothing in any variant. The closest is skip-a-month at t = −1.89, one of 16 cells
  in this table, so it is what chance alone would produce.
- The old measure survives most variants because the look-ahead does not depend on bucket count, weights or
  the size of the firm. It weakens with Amihud and size controls, which does not mean it is a liquidity
  effect: a confound that is not liquidity can still be partly absorbed by liquidity proxies.
- It is not bid-ask bounce. Skipping a month leaves the old measure almost intact (t = −3.45), and bounce
  would die after one month.

## What this changes

- **Notebook 01** now builds turnover from the month's traded value (`devdata.load_panel`), and its text
  says why. Its earlier claim of a strong turnover effect is withdrawn.
- **The grid stands.** Its turnover test was built correctly; the −0.72 is a fair summary of a null result,
  net of costs and in the pre-registered direction.
- **Related observation, not investigated further.** The broad panel's `Amihud` field behaves like
  |monthly return| / last day's share volume: in a log regression its elasticity is 0.997 on |return|,
  −0.969 on the last day's share volume, −0.024 on the month's share volume and 0.002 on price
  (`composition.csv`). That is a one-day, share-count measure with no price in it, so it is not Amihud's
  dollar-volume ratio. It does not carry the `ajexdi` look-ahead (elasticity 0.001). The broad composite gives
  `Z_Amihud` a weight of 0.10, so this deserves a separate check before anyone relies on the liquidity leg.

## What would confirm a turnover effect

Nothing here supports one. If someone still wants to test turnover, the honest route is a written
pre-registration first: one definition (the month's traded value over market cap), one direction, one
construction, one cost model and one pass rule, fixed before looking at any new data. The 65-test grid's
2020+ hold-out is untouched. Its pre-registration allows one nominated specification to be scored there once,
so spending it on turnover would need that pre-registration and a reason to prefer turnover over every other
candidate. It should not be used casually, and nothing in this document has looked at it.

## Lessons for research hygiene

1. Read the sign convention of a results file before comparing numbers. The grid signs each test by its
   predicted direction; the notebook did not.
2. Compare like with like: gross against gross, the same direction, the same months.
3. Check what a vendor field means, not what its name suggests. `PX_VOLUME` was one day, not a month.
4. Split-adjusted prices are fine inside returns (the factor cancels in a ratio) and wrong in levels. Any
   level built from `PX_ADJ` is suspect, because the adjustment factor knows the future.
5. When a variable that "should" be weak turns out strong, look for leakage before looking for economics.
   Here, a sort on the adjustment factor alone gave t = −6.77, larger than any genuine signal in the project.

## Reproduce

```bash
python notebooks/interactive/turnover_discrepancy.py      # needs DATA_DIR (broad panel, Compustat Security Daily)
SGX_GRID_PANEL=/path/to/sgp_panel_monthly.csv python notebooks/interactive/turnover_discrepancy.py   # adds rows 1-3 and the part-A rebuild
```

Without `SGX_GRID_PANEL` the script omits rows 1 to 3, the IC row and `grid_part_a_rebuilt.csv`. The committed
files were written with it set. Runtime is under a minute.
