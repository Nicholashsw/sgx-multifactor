# Curriculum: from first principles to defending the SGX results

Seven short lessons. Each one starts with a question, gives the intuition and the minimum maths, works one
example with this repository's numbers, asks you to predict something before you check it in a notebook, and
ends with the interview questions you should expect.

Every number here is computed by `notebooks/interactive/curriculum_numbers.py` and stored in
`results/curriculum/numbers.csv` (column `key`), or comes from the notebook cell named next to it. Lesson 1 needs
the licensed panel; the rest read committed files only. Numbers marked *assumption* are illustrations, not data.

Notation: a decile long-short buys the top tenth of stocks by a score and sells the bottom tenth. "t" is the
mean monthly return divided by its Newey-West standard error (6 lags).

---

## Lesson 1. Building a factor on a thin market

**Question.** How many stocks are in each bucket of a decile sort on SGX, and what does that do to the noise?

**Intuition.** A sort compares the average return of two small groups. On SGX the point-in-time index list is
small, so each group is small, and a few stocks decide its return. More buckets push the two ends further into
the tails, which widens the spread, but each end holds fewer names, which adds noise.

**Minimal maths.** A bucket of $N$ equal-weight names with idiosyncratic volatility $\sigma_i$ has idiosyncratic
noise about $\sigma_i/\sqrt{N}$ a month. A sort's t-statistic is roughly $\bar r / (\sigma/\sqrt{T})$ for $T$
months.

**Worked example** (development 1994-12 to 2019-11, `devdata.load_panel`). Members with a momentum score and a
next-month return: median 186 a month, minimum 97, maximum 289. A decile holds 9 to 28 names. With an
*assumption* of 12% monthly idiosyncratic volatility, a 9-name bucket carries $12\%/\sqrt{9} = 4\%$ of noise a
month, more than any premium in this repository. Gross equal-weight 12-1 momentum, top minus bottom:

| Buckets | %/mo | NW t |
|---|---|---|
| 3 | 0.50 | 1.35 |
| 5 | 0.81 | 1.74 |
| 10 | 1.29 | 2.25 |

**Open:** notebook 01, section 2 (bucket sizes) and section 3 (the sort, with its bucket slider).

**Exercises**

1. Before moving the slider in notebook 01 section 3 from 5 to 10 buckets, predict: does the momentum t go up
   or down?
2. Section 4 of notebook 01 shows 40 cells (buckets x rebalance interval). If you quote the best cell, what have
   you done?
3. Why does a held stock keep its return in the sort even after it leaves the index?

<details><summary>Answers</summary>

1. Up, from 1.74 to 2.25. The ends move into the tails faster than the noise grows. It need not go this way on
   another factor: try Smallness.
2. A specification search. The best of 40 correlated cells is biased upward; quote the pre-set cell (decile,
   monthly) and say how many you looked at.
3. You bought it at $t$ knowing only what was true at $t$. Dropping it when it leaves would use information from
   after the formation date.
</details>

**Interview questions**

- *Why not deciles everywhere?* With 97 members in the thinnest month a decile is 9 names. Terciles or quintiles
  trade spread for noise; I report the pre-set decile and show the others as a robustness check, not a choice.
- *Your momentum t is 2.25. Is momentum real on SGX?* Gross, development, one cell of a searched surface. The
  pre-registered grid's decile momentum, net of a flat 25 bp, has t = 1.76. Weak evidence, and it is before
  spreads (lesson 3).
- *What would change your mind?* A pre-registered, cost-aware test on data I have not seen.

---

## Lesson 2. Survivorship bias runs backwards on SGX

**Question.** If you backtest only on firms that still exist, do you overstate returns?

**Intuition.** The textbook says yes: dead firms failed, so dropping them flatters the sample. On SGX most exits
are takeovers, and a takeover target rises before it leaves. Dropping it removes winners. There is a second,
separate bias: using today's index members historically picks firms that later grew into the index. The two
have opposite signs, and earlier drafts mixed them up.

**Minimal maths.** Bias = return of the survivor-only sample minus the return of the full point-in-time sample.
Negative bias means the survivor sample understates.

**Worked example** (`numbers.csv`, lesson 2).

- Broad Compustat long-short alpha: survivor-only 0.46% a month (t = 1.01), point in time 1.32% (t = 3.82).
  Using survivors *hides* the result (`canonical_table2.csv`).
- Delisting bias: −0.89 pp a year; after the code-10 adjudication the bracket is −0.88 to −0.50 under harsh
  terminal-return assumptions (`code10_sensitivity.csv`). 61 of the 115 code-10 exits in the worksheet match a
  completed takeover in SDC.
- The other bias: a blue-chip book built from today's members has a long Sharpe of 1.002; the point-in-time
  version 0.447 (`survivorship_summary_final.csv`). Here survivorship (index look-ahead) *flatters*.

**Open:** README figure `figures/surv_bias_both_universes.png`; notebook 01 section 1 for how membership is
taken point in time.

**Exercises**

1. Predict the sign of the bias for a book that holds only current STI members back to 2003.
2. Why is −0.89 pp a year called an upper bound on the magnitude?
3. If every unresolved exit were a wipeout (−100%), which way would the bias move?

<details><summary>Answers</summary>

1. Positive (it flatters): that is the 1.002 against 0.447 case. It is index look-ahead, not delisting.
2. Some code-10 exits may be wipeouts, which would pull the bias toward zero. Forcing them to −100% moves it to
   −0.50 at the harshest (`code10_sensitivity.csv`).
3. Toward zero (less negative), as above.
</details>

**Interview questions**

- *Isn't survivorship bias always positive?* For delisting on SGX, no: −0.89 pp a year, because exits are mostly
  takeovers. For index-membership look-ahead, yes. They are different biases and must be reported separately.
- *How sure are you?* The sign survives the harshest terminal-return assumption I could justify (−0.50). 49
  exits are still unresolved, so the magnitude is a bracket, not a point.
- *What does it mean for the strategy?* The point-in-time construction is mandatory; the survivor version would
  have made me abandon a real gross signal (t = 1.01 against 3.82).

---

## Lesson 3. The cost waterfall, and why spreads dominate

**Question.** How much of a 1.661% a month gross spread survives SGX trading costs?

**Intuition.** Every month the book replaces part of each leg. Each replaced name is sold and another bought, and
each trade pays half the bid-ask spread. Small, illiquid names carry the widest spreads, and SGX factor signals
concentrate in those names.

**Minimal maths.** With one-way turnover $\tau$ per leg per month and average half-spread $s$ on the names traded,
the monthly spread cost of a long-short book is $2 \text{ legs} \times 2 \text{ trades} \times \tau \times s = 4\tau s$.
The break-even half-spread is $s^* = r^{\text{gross}} / (4\tau)$.

**Worked example** (`waterfall_schemes_traded_days.csv`, 2003 to 2026, composite decile long-short, costs on the
names traded):

| Stage | %/mo | t |
|---|---|---|
| Gross | 1.661 | 5.13 |
| + Corwin-Schultz spreads | 0.920 | 2.74 |
| + Markit availability screen | 0.611 | 1.81 |
| + Markit borrow fee | 0.366 | 1.08 |

Turnover is 0.309 a leg a month. Spreads cost 0.741% a month, 57% of the total. That implies an average
half-spread of $0.741 / (4 \times 0.309) = 0.60\%$, 60 bp, on the names traded. The break-even half-spread is
$1.661 / (4 \times 0.309) = 1.34\%$ for spreads alone, but borrow also has to be paid.

**Open:** notebook 02 section 1 (half-spread multiplier $m$ on six development books) and section 6 (this table).

**Exercises**

1. In notebook 02 section 1, predict the break-even $m$ of plain momentum, equal weight, before you look.
2. Spread cost is linear in $m$. At $m = 2$, what is left of the composite's 1.661% before borrow?
3. Why can a book with break-even $m$ slightly above 1 still lose money compounded at $m = 1$?

<details><summary>Answers</summary>

1. 0.89 (notebook 02 table). Plain momentum does not survive its own estimated spreads; residual momentum,
   equal weight, reaches 1.46.
2. $1.661 - 2 \times 0.741 = 0.179\%$ a month, before availability and fees.
3. Break-even is on the arithmetic mean; compounding subtracts roughly $\sigma^2/2$, so a volatile book with a
   small positive mean can compound negative.
</details>

**Interview questions**

- *Why do spreads dominate, not fees?* The book trades a third of each leg every month, and the names it trades
  have wide spreads. Fees only apply to the short leg's held names.
- *How do you know your spread estimate is right?* I don't. Corwin-Schultz infers spreads from daily highs and
  lows; across four spread-estimator and charging conventions the fully costed alpha runs 0.06 to 0.54% a month,
  none significant (README, ledger D1c). That range is the honest answer.
- *What would make it tradeable?* Lower turnover (slower signals, banding) or trading only the liquid names, both
  of which must be designed before looking at net results.

---

## Lesson 4. Borrow constraints and the short leg

**Question.** Where does the gross spread come from, and can you capture that part?

**Intuition.** On SGX the signal is strongest in the names you would short: small, unloved, often not lendable.
If you cannot borrow a stock you cannot short it, and if you can, you pay a fee.

**Minimal maths.** Long-short return = long leg return − short leg return − fees on the short. A long-only book
keeps the long leg against the benchmark.

**Worked example** (`waterfall_schemes_traded_days.csv`). Long-only top decile: gross 0.404% a month (t = 1.64);
after spreads 0.091% (t = 0.36). The long-short gross is 1.661%, so about 1.26% a month of the gross spread does
not come from the long side. On the short side, the availability screen costs 0.309% a month and the fee another
0.245%.

**Open:** notebook 02 section 1, switch "Charge the Markit borrow fee" off and on; section 6.

**Exercises**

1. Predict: if borrow were free and always available, what would the composite keep after spreads?
2. Why does the availability screen cost more than the fee?

<details><summary>Answers</summary>

1. 0.920% a month (t = 2.74), the stage-2 row. That is the most the strategy could keep with perfect borrow.
2. The screen drops the names that cannot be borrowed from the short leg. If those are the names the signal
   likes most to short (plausible, not tested here), losing them costs more than paying fees on the rest.
</details>

**Interview questions**

- *Why not just run it long-only?* Long-only after spreads is 0.091% a month, t = 0.36. The signal lives in the
  short leg.
- *Is the Markit data realistic?* It is indicative lending data, not a broker quote; recall and squeeze risk are
  not modelled, so the true short-side cost is, if anything, higher.

---

## Lesson 5. Multiple testing: the 65-test grid, BHY, about 605 tests overall, deflated Sharpe

**Question.** If you run many tests, how high must a t-statistic be before it means something?

**Intuition.** Each test at 5% has a 1 in 20 chance of a false positive. Run 65 and you expect about three by
luck, and the largest of them looks impressive.

**Minimal maths.** Bonferroni bar for $M$ tests, two-sided 5%: $t^* = \Phi^{-1}(1 - 0.025/M)$. Expected largest
$|t|$ of $M$ independent null tests: $\int_0^\infty 1 - (2\Phi(x)-1)^M\,dx$. BHY controls the false discovery
rate under dependence by multiplying Benjamini-Hochberg's threshold by $1/\sum_{i=1}^M 1/i$. The deflated Sharpe
ratio asks how likely the best Sharpe is to be above zero after allowing for the number of trials and for skew
and fat tails.

**Worked example** (`spec_results_N65.csv`, development 1995 to 2019; its returns are net of a flat 25 bp).
65 tests: 24 above $|t| = 1.96$, 1 above 3.0 (3.675), 0 pass BHY (smallest adjusted p 0.074). The Bonferroni bar
for 65 tests is 3.36, and the expected largest $|t|$ under the null is 2.60. Across the repository's result files
there are 605 registered tests (notebook 02 section 3); their Bonferroni bar is 3.94. The grid's largest
deflated-Sharpe probability is 0.84, below the usual 0.95.

**Open:** notebook 02 section 3 (the M slider) and section 2 (brush the 48 composite variants); notebook 01
section 4 (40 cells of one sort).

**Exercises**

1. If all 65 grid tests were null and independent, how many would you expect above 1.96? Compare with 24.
2. Predict the Bonferroni bar at $M = 605$ before moving the slider.
3. The one test above 3.0 is at 3.675, above the 65-test bar of 3.36. Why does it still fail BHY?

<details><summary>Answers</summary>

1. $65 \times 0.05 = 3.25$. Seeing 24 says there is some structure, but the tests are correlated (48 of them are
   variants of one composite), so 24 is not 24 independent pieces of evidence.
2. 3.94.
3. BHY multiplies by $\sum_{i=1}^{65} 1/i$ to allow for dependence, which turns its p into 0.074.
</details>

**Interview questions**

- *How many tests did you run?* At least 605 registered ones, plus exploratory runs that were never logged, so
  605 is a lower bound. Against it, Bonferroni asks for about 3.9.
- *Isn't Bonferroni too harsh for correlated tests?* Yes, which is why BHY is the main correction. Nothing passes
  either.
- *What is the deflated Sharpe telling you?* The best grid Sharpe has a 0.84 probability of being positive once
  the search is accounted for; I need 0.95 to call it a finding.

---

## Lesson 6. Hold-out discipline, and what "spent" means

**Question.** When is an out-of-sample test honest, and why can you use it only once?

**Intuition.** A hold-out is data you promise not to look at until the test is fixed. Once you look, every later
decision is informed by it, so it stops being out of sample. "Spent" means that has happened.

**Worked example** (`resmom/comparison_dev.csv`, `resmom/comparison_final.csv`, display only). The pre-registered
rule: residual momentum beats plain 12-1 momentum on net Sharpe in at least 2 of 3 weighting schemes, in
development and then in the hold-out. Development: 3 of 3. Hold-out: 0 of 3. It fails, as recorded. In the same
hold-out plain momentum's equal-weight net Sharpe is 0.85, against −0.04 in development.

**Open:** notebook 03 section 4 (no controls on purpose).

**Exercises**

1. Predict what a reviewer says if you now switch to plain momentum because of its 0.85.
2. Which hold-outs in this repository are still unseen?

<details><summary>Answers</summary>

1. That the choice was made on the hold-out, so 0.85 is an in-sample number. A claim would need new data or a
   fresh registered period.
2. The 65-test grid's 2020+ hold-out (untouched) and the A3-cost hold-out (queued, not run). Residual momentum,
   A2, the news layer and the Kalman extension have been spent (`notebooks/interactive/README.md`).
</details>

**Interview questions**

- *Your hold-out failed. Wasn't the research a waste?* No: the test was fixed before the data was seen and the
  answer was no. That is the most credible result in the project.
- *Why not use 2020 to 2026 again for a different idea?* For momentum it has been seen. Anything I tune now would
  be validated on data that helped choose it.

---

## Lesson 7. Case study in research hygiene: the turnover discrepancy

**Question.** Notebook 01 once showed a turnover sort at t = −3.83; the grid says −0.72. Which is right?

**Intuition.** Before believing a surprising number, rebuild the reference result and walk from it to the new
one, changing one choice at a time.

**Worked example** (`turnover_discrepancy/steps.csv`, development only). The grid (−0.72) is low minus high, net of
25 bp. Gross and high minus low, the grid's construction gives −0.17. Swapping a month's traded value for the last
day's volume gives −0.86. Using the split-adjusted price `PX_ADJ` gives −3.83. That price divides by an
adjustment factor that knows about future splits and consolidations: sorting on the factor alone gives
t = −6.77. With a clean measure the turnover spread is t = 0.17.

**Open:** `docs/turnover_discrepancy.md`; notebook 01 section 3 with Factor = Turnover.

**Exercises**

1. Before reading the document, rank these by how much they move the t: costs, sign convention, panel, one day
   of volume, price adjustment.
2. Why is a split-adjusted price harmless in a return but harmful in a level?

<details><summary>Answers</summary>

1. Price adjustment (−0.86 to −3.83), then one day of volume (−0.17 to −0.86), then the sign flip and costs
   together (−0.72 to −0.17); the panel barely matters.
2. In a return the factor cancels (price today over price last month, both divided by the same factor when no
   event falls in between). In a level, the factor depends on events after the date.
</details>

**Interview questions**

- *Tell me about a time a result was too good.* This one: t = −3.83 from a field that leaked future corporate
  actions. I found it by reproducing the reference number first.
- *How do you guard against it now?* Build every level from unadjusted prices and raw volumes, check vendor fields
  against the raw daily file, and treat any t above the strongest known signal as a bug until shown otherwise.
- *Is there a turnover effect on SGX?* Not in development once measured cleanly. Testing one would need a
  pre-registration first.
