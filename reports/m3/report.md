# M3 Report: Flight Delay Explorer

Team: [names]. Repo: https://github.com/ypneeeee/flight-delay-explorer. Site: https://ypneeeee.github.io/flight-delay-explorer

## 1. What we built
A static website that ranks flight options for a route by historical delay and cancellation rates, using BTS records
for Jan 2025 - Jun 2026 (10,489,992 rows, 41 columns). A delay is an arrival delay of at least 15 minutes. The delay
rate uses completed, non-diverted, labeled flights; the cancellation rate uses all flights, so the two denominators differ.
Python builds the model scores and history summaries; JavaScript recomputes probabilities in the browser.

## 2. Evidence that it is correct
- **Hand-computed fixture.** `tests/fixtures/mini.parquet` has 11 flights. For LAX->SAN on AA, 7 rows give delays
  14, 15, 30, 45, missing, cancelled, diverted -> 4 eligible, 3 late, rate 75%. SAN->LAX is a different route
  (2 flights, 1 late). Tests check these exact values, including the 14/15-minute boundary.
- **CI.** GitHub Actions on Python 3.9 with pinned dependencies: 30 tests (25 ok, 4 skipped, 1 expected failure) and
  10 regression tests ok. Logs in `reports/test_output/`.
- **Data contract.** `tests/test_data_contract.py` checks 41 columns, types, `Distance` > 0, valid `DepTimeBlk`
  values, date range, and null labels for cancelled/diverted flights. [State whether the full-data run passed locally.]
- **Spec traceability.** `reports/m3/spec_evidence.md` maps each spec check to a test and lists spec changes with reasons.
- **Browser/Python parity.** `test_browser` compares JavaScript and Python probabilities to 1e-12. [Report the local result;
  it is skipped in CI.]

## 3. Scaling
Measured at 1%, 10% and 100% of the data (`reports/m3/performance_budget.md`). At full size: aggregation 44.2 s,
whole training step 48.6 s (includes aggregation), peak memory 10.9 GB, each EDA script under 8 s. Aggregation grows
roughly linearly; model fitting is capped at 300,000 sampled rows so it is nearly flat (about 4-6 s). All budgets are
met on a 16 GB machine; the 10.9 GB peak is too large for an 8 GB machine. The benchmark loads the whole file before
sampling, so it does not measure loading scaling. The budget was set after measuring.

## 4. Trade-offs
- **18 months of data, not more.** Keeps the file and the memory manageable; costs seasonal coverage.
- **Sampled training (<= 300,000 rows).** Fit time stays flat; the model sees a sample, not every flight.
- **Static site.** No server to run; predictions are precomputed or recomputed in the browser, so nothing is live.
- **Training cut-off 2026-03-31, Apr-Jun held out for validation.** Avoids testing on the training period.

## 5. Limitations
- Months Jul-Dec exist for one year only, so seasonal comparisons are weak.
- No live weather or real-time schedule data; the site ranks observed history, not available flights.
- CI skips the full-data tests, the trained-model test and the browser-parity test.
- The nationwide EDA script cannot run on tiny inputs (expected failure in the test suite).
- The AUC of about 0.61 comes from the midterm model. The regression CSVs predate an encoding fix, so we
  **do not cite any AUC** until the model is retrained. [Replace with the new number if it is rerun.]

## 6. Why we consider it done
[Write this by hand: which acceptance criteria are met with evidence, which are partial, and why the remaining gaps
are acceptable for this milestone.]

## 7. Agent use
See `reports/m3/agent_use_log.md`.
