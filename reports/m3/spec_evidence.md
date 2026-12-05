# Spec evidence (M3 criterion 1)

Spec: *Flight Delay Explorer, M2 Project Update, 23 Nov 2026* (4 FR + 3 NFR, 10 test cases).
Test evidence: GitHub Actions run on Python 3.9, output saved in `reports/test_output/test_output_tests.txt`
(55 tests: 42 ok, 12 skipped, 1 expected failure; includes `tests/test_data_contract.py` and the logistic-regression tests).
Tests that need the full parquet, the trained model or Node are skipped in CI. They were run locally and all passed;
the log is `reports/test_output/local_tests_full.txt` (Python 3.11).

## 1. Requirement status

The spec marked all seven requirements P0. Revised below. Rule: P0 = a wrong result would mislead a traveller or invalidate the model;
P1 = needed for a stated deliverable; P2 = convenience feature added after the spec.

| ID | Requirement (short) | Priority | Status | Evidence |
|---|---|---|---|---|
| FR-01 | Nationwide EDA: counts, delay and cancellation rates by month, airline, origin, departure block; focused EDA: quarterly and LAX/SAN comparisons | P0 | Met on the fixture; full-data run not in CI | UT-01 `UT01EligibleDelayRate`; FT-01 `test_focused_eda_on_mini`; committed `reports/preliminary_eda/`, `reports/subset_eda/` |
| FR-02 | Both pipelines export 6 PNGs each, CSV aggregates, 2 Markdown reports | P1 | Met on the fixture; full-data run not in CI | 6 PNGs in each `figures/` dir; both reports committed; `preliminary_eda/tables/` (14 CSVs) and `subset_eda/tables/` (8 CSVs) committed. `test_nationwide_eda_on_mini` is an expected failure; `test_both_pipelines_on_full_data` is skipped in CI and passed locally |
| FR-03 | Accept origin, destination, date, optional filters; list airline x departure-block options on the directional route; no-match message | P0 | Met | UT-03 `UT03RouteFiltering` (4 tests); `test_explorer.test_missing_route_sparse_options_and_window`. The no-match text is in `website/app.js` and is not covered by a Python test |
| FR-04 | Logistic regression on eligible records, target ArrDelayGE15; score and rank candidates ascending; odds-ratio table with CI; probabilities in [0,1] | P0 | Met, with a caveat | FT-04 `test_ft1_end_to_end`; `reports/regression/odds_ratios.csv`, `metrics.csv`; website scoring `test_explorer`. **Caveat:** the regression README says these CSVs predate an encoding fix; re-run before quoting any figure from them. Confidence intervals need `statsmodels`, which CI does not exercise |
| NFR-01 | Preserve missing labels; exclude cancelled/diverted/unlabeled flights from delay metrics and training | P0 | Met | UT-01, UT-02, UT-04 `test_ut1_filter`, `test_features.test_filters_invalid_outcomes_and_features`; `FullDataChecks` and `FullContract` skipped in CI, passed locally |
| NFR-02 | Only pre-departure information; chronological split; learned transformations fit on training data only | P0 | Met | UT-05 `test_ut3_no_leakage_columns`; `test_ut4_time_split`; `test_ft3_no_time_leakage`; `test_booking_date_and_leakage_contract`. In `fit_and_evaluate` the pipeline is fit on the training split (`pipeline.fit(train, y_train)`) |
| NFR-03 | Same inputs give the same results; fixed seed | P1 | Met on the fixture | FT-05 `test_ft2_reproducible`; seeds `SEED` (regression) and `random_state=42` (`flight_explorer/train.py`, `analysis/scaling.py`) |
| NFR-04 (new) | Performance budget | P1 | Met, see note | `reports/m3/performance_budget.md` (written after measuring; peak 10.9 GB) |

## 2. Spec check to test mapping

The regression file numbers its tests differently from the spec; each test that maps to a spec check carries a `# Spec: …` comment.

| Spec check | Test | Coverage | In CI? |
|---|---|---|---|
| UT-01 | `tests/test_mini_fixture.py::UT01EligibleDelayRate` (2) | Full | Yes |
| UT-02 | `UT02ThresholdAndNullHandling` (2) | Full for the data's flag columns; it does not test code in this repo | Yes |
| UT-03 | `UT03RouteFiltering` (4) | Full for filtering. These tests call `rank_options` with a fitted model, so they are planner-level; `test_probabilities_are_valid` is closer to FT-03 | Yes |
| UT-04 | `tests/test_logistic_model.py::test_ut1_filter` (`# Spec: UT-04`) | Full | Yes |
| UT-05 | `tests/test_logistic_model.py::test_ut3_no_leakage_columns` (`# Spec: UT-05`) | Full | Yes |
| FT-01 | `FT01EdaArtifacts` | Partial: focused EDA on the mini fixture passes; nationwide EDA expected-fails; full-data run skipped in CI | Partly |
| FT-02 | `UT03RouteFiltering` (matching and missing route), `test_explorer.test_missing_route_sparse_options_and_window` | Partial: empty result for a missing route is tested; the user-facing no-match message is not | Yes |
| FT-03 | `test_probabilities_are_valid` ([0,1]); `test_explorer.test_export_and_app_scoring_match_training` (order and scores); `test_date_features_use_bts_weekdays_and_no_outcomes` (no post-flight features) | Partial: "query twice, same result" and "not shown as bookable tickets" have no test | Yes |
| FT-04 | `tests/test_logistic_model.py::test_ft1_end_to_end` (`# Spec: FT-04`) | Full | Yes |
| FT-05 | `tests/test_logistic_model.py::test_ft2_reproducible` (`# Spec: FT-05`) | Full | Yes |

Regression tests with no spec number: `test_ut2_rare_origin_merge` (spec 2.4, rare origins merged on training data),
`test_ut4_time_split` and `test_ft3_no_time_leakage` (NFR-02), `test_ut5_top_origins_subset`,
`test_ft4_planted_effect` (model recovers a known planted effect),
`test_single_row_encoding_preserves_training_category` (the website scores one row at a time).
Note: the spec says 5 unit + 4 functional regression tests; there are now 6 + 4.

## 3. Spec changes, with reasons

| Added after the spec | Evidence | Reason |
|---|---|---|
| Delay-cause summaries | `test_causes` (3) | Spec lists reported causes under EDA; the website shows them per option. The denominator is delay minutes, not flights, which is easy to get wrong |
| Booking-date features, lookup with holdout excluded, cancellations counted | `test_features` (3), `test_explorer` (6) | The web planner scores a future date and must not use outcomes or held-out months |
| Flight numbers per option | `test_flight_codes` (2) | Shown on the site; must not invent codes if the column is missing |
| Airline links and departure labels | `test_presentation` (2) | Usability. Links open the airline's own site; nothing is sold or booked, so the "no ticket purchase" non-goal still holds |
| Browser vs Python parity (1e-12) | `test_browser` (skipped in CI: needs Node and the model; passed locally) | Probabilities are recomputed in JavaScript and must match the saved model |
| Data contract | `test_data_contract` | Types, ranges, 41 columns, null labels for cancelled/diverted flights |
| Sort by cancellation rate | website feature | Delay rate alone hides cancellations; sorting by cancellation rate helps users who cannot risk one |
| CSV download | website feature | Lets users keep the ranked options and compare them outside the page |
| Model cut-off 2026-03-31 (Apr-Jun validation), training capped at 300,000 rows | `flight_explorer/train.py` | Spec's FT-04 used 2025-02-15 on a 6,000-row fixture; the site model uses 18 months of data and needs a bounded fit time |
| Performance budget (NFR-04) | `performance_budget.md` | Requested by the M3 rubric |

## 4. Bad-input rules to add to the FRs

| FR | Bad input | Required behaviour | Test |
|---|---|---|---|
| FR-01 | Cancelled, diverted or unlabeled flight | Excluded from the delay denominator; counted in the cancellation rate | UT-01 |
| FR-01, NFR-01 | Missing arrival delay | Flag stays NULL, not 0 | UT-02 `test_missing_delay_stays_missing` |
| FR-03 | Invalid or missing travel date | `ValueError("Choose a valid travel date.")` in Python; the page rejects it in `website/scoring.js` | **No test yet** |
| FR-03 | Month not in the training data | `ValueError` asking for another month | `test_missing_route_sparse_options_and_window` |
| FR-03 | Route with no history (e.g. LAX to XXX, SAN to SFO) | Empty result, no error; the site shows a no-match message | `test_missing_route_returns_no_options` |
| FR-03 | Reverse route | Different results (directional) | `test_reverse_route_is_different` |
| FR-03 | Fewer than `min_samples` completed flights | Option omitted; empty result if none remain | `test_missing_route_sparse_options_and_window` |
| FR-04 | Row with missing target, cancelled or diverted | Dropped before fitting | UT-04 |
| FR-04 | Category not seen in training | Encoded as all zeros, no error (the sklearn warning in the CI log) | `test_single_row_encoding_preserves_training_category` |
| FR-03 | Airport code in lower case | Not reachable from the page: origin and destination are `<select>` elements, so users cannot type a code. `rank_options` itself compares exactly | None needed |
| FR-02 | `--data` path missing | Not tested; the script stops with the reader's file-not-found error | None |
| Data | Wrong column count, bad dtype, `DepTimeBlk` outside the BTS blocks, dates outside Jan 2025 to Jun 2026 | Contract test fails | `test_data_contract` |

## 5. Known limitations

- `test_nationwide_eda_on_mini` is an expected failure: `preliminary_eda.py` ranks airlines only with at least 100,000 flights (hard-coded).
- CI skips the full-data tests, the trained-model test and the browser-parity test. They were run locally and passed (`reports/test_output/local_tests_full.txt`, Python 3.11).
- CI runs on Python 3.9 (the pinned environment); the scaling benchmark and the local test log were run on Python 3.11.
- UT-02 checks precomputed flag columns in the data, not code in this repo.
- Spec UT-01, UT-02 and FT-01 originally had no tests; they were added in the mini-fixture commit.
