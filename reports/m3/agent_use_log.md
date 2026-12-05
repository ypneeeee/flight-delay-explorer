# Agent-use log

Tools used: **[list what the team actually used, e.g. Claude chat, Codex/ChatGPT, Copilot, ...]**.
What each was used for: **[e.g. drafting tests, reviewing the repo against the rubric, writing CI]**.
Rule we followed: AI output was checked by running it; reflections and the peer evaluation were written by hand.

## Where the agent was wrong, and how we found out

### 1. Wrong scaling prediction (found by measurement)
- **Claim:** while planning the benchmark, the assistant said fitting would stay flat because of the
  300,000-row training cap, "and the growth would be in reading and aggregation".
- **What the measurement showed** (`reports/scaling/scaling.csv`): reading was flat at about 4.1 s at every size,
  because the script loads the whole file before sampling. Aggregation did grow (0.64 s -> 7.57 s -> 44.17 s).
  The `train_model` row also looked like it grew (1.78 -> 13.24 -> 48.57 s), because it includes `build_lookup`.
- **How we found it:** by reading the CSV instead of trusting the prediction.
- **Fix:** the budget document now says aggregation is what scales, and notes that loading is not measured.

### 2. Hard-coded local path in a test (found by CI / review) — **[confirm who wrote it]**
- `tests/test_browser.py` hard-coded a node binary inside `/Applications/ChatGPT.app/...`.
  That path exists only on one machine, so the test would fail on any clean environment.
- It also needed `artifacts/flight_model.joblib`, which is git-ignored.
- **How we found it:** when reviewing the repo for CI, we saw the path and ran the test without the model file
  (`FileNotFoundError`).
- **Fix:** use `shutil.which("node")` and `skipUnless` for node and the model file. CI went green.

### 3. [Optional] Single-row inference dropped categories — **[only keep this if it really happened]**
- `regression/test_logistic_model.py::test_single_row_encoding_preserves_training_category` exists.
  If this test was added after a real bug, describe the bug, who introduced it, and how it was found.
  Otherwise delete this section. Do not write it from guesswork.

## Unverified output we kept out of the report
- A toy example (two airlines, 10 flights each) was given by the assistant from theory, never run. We did not use
  it; the report's worked example comes from the hand-computed mini fixture (`tests/fixtures/mini.parquet`).
