# Start here

**The question.** Can you beat the Singapore market by ranking stocks on value, momentum, quality and
liquidity, buying the top tenth and selling the bottom tenth, after paying real trading and borrowing costs?

**The answer in three lines** (all from the README and `results/verified/`):

1. On paper, yes: the preset composite earns 1.661% a month gross (t = 5.13, 2003 to 2026).
2. In practice, no: spreads, borrow availability and borrow fees take it to 0.366% a month (t = 1.08).
   The long-only book keeps 0.09% a month after spreads. Spreads are the largest leak.
3. Under honest multiple-testing control nothing survives: 0 of the 65 pre-registered grid tests pass BHY,
   and survivorship bias on SGX runs backwards (−0.89 pp a year, dead names were mostly takeovers).

## What is validated, what is preliminary, what is in progress

| Status | What | Where |
|---|---|---|
| Validated | Every headline number in the README, traced to an executed run | `VERIFICATION_LEDGER.md`; `tests/test_claims.py` checks the README and paper against `results/verified/` |
| Validated | Residual momentum: pre-registered, hold-out scored once, failed (0 of 3 schemes) | `results/resmom/PREREG.md`, notebook 03 section 4 |
| Preliminary | Everything in the interactive notebooks: development data only, exploratory | `notebooks/interactive/` |
| Preliminary | The turnover discrepancy: notebook 01's strong turnover result was look-ahead; the grid's null stands | `docs/turnover_discrepancy.md` |
| Open | The broad panel's `Amihud` field is a one-day share-volume ratio; its effect on the composite is unchecked | same document |
| In progress | A3-cost hold-out: queued, not run, not read anywhere | `notebooks/interactive/README.md` |
| In progress | Code-10 delisting adjudication: 49 exits unresolved | `results/verified/code10/` |

## A 15-minute path

1. README, "Main result" and "What didn't work" (3 min).
2. `docs/curriculum.md`, lesson 3 (the cost waterfall) and lesson 5 (multiple testing) (5 min).
3. Notebook 02, section 1: move the half-spread slider and watch the books cross zero (3 min).
4. `docs/turnover_discrepancy.md`, "The short answer" (2 min): how a strong result turned out to be leakage.
5. `VERIFICATION_LEDGER.md`, rows D1c and G1 (2 min): the evidence behind the two headline claims.

## Run the notebooks from a fresh clone

Python 3.11 or later (the repository is tested on 3.13).

```bash
git clone <repo> && cd sgx-multifactor
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt marimo altair pyarrow
marimo edit notebooks/interactive/02_costs_constraints_tradeoffs.py    # opens in the browser
python -m pytest -q tests                                              # needs no licensed data
```

Without licensed data (the normal case for a fresh clone) every notebook still runs: sections that need the
panels are left blank and the committed aggregates in `results/` are shown. `SGX_NOTEBOOK_NO_DATA=1` forces that
mode. With NTU-equivalent entitlements, put the exports under `DATA_DIR` (default `~/datasets`, layout in
`DATA.md`) and add a local `config.py` at the repository root that defines the paths; it is git-excluded.
`SGX_GRID_PANEL` points `notebooks/interactive/turnover_discrepancy.py` at the original grid panel.
