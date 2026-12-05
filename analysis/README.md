# Analysis

| Script | Purpose |
| --- | --- |
| `preliminary_eda.py`, `subset_eda.py` | Exploratory analysis; write to `reports/preliminary_eda/` and `reports/subset_eda/` |
| `logistic_model.py` | Logistic regression and the model specification shared with the website |
| `scaling.py` | Scaling benchmark; writes `reports/scaling/scaling.csv` |
| `make_mini_fixture.py` | Builds `tests/fixtures/mini.parquet` |

Commands for each are in the [README](../README.md#development). The rest of this
page covers the logistic regression.

## Logistic regression

Models arrival delay ≥15 minutes among completed, non-diverted flights using
airline, origin, month, weekday, departure window, and log-distance. Its
associations are not causal effects, and odds ratios are not probability ratios.

### Run

```bash
pip install pandas scikit-learn statsmodels pyarrow

# midterm analysis, from the repository root
python -m analysis.logistic_model --data full_data_25q1_26q2.parquet --out reports/regression

# tests (include tests/test_logistic_model.py)
python -m unittest discover -s tests -v
```

Results are written to [`reports/regression/`](../reports/regression/).

### Relation to the website model

The website's training command (`python -m flight_explorer.train ...`) uses
`build_prediction_pipeline()` from this module and saves the fitted encoding and
estimator together. Its default training range covers more seasons than the
original analysis. Destination filters observed route options and supplies
distance; it is not a separate regression feature, so rankings do not capture
destination-specific effects beyond distance, or route-specific airline/time
interactions.

### Limitations

- The existing CSVs in `reports/regression/` predate an encoding correction and
  have not been regenerated. Their AUC is about 0.611 (modest discrimination); the
  recorded log loss is 0.505 versus 0.517 for a constant-rate baseline. Rerun
  before treating them as results for the corrected code.
- The midterm default trains on January–February and evaluates March. March is an
  unseen month, encoded as the training reference category, so that evaluation
  cannot establish a learned March effect or year-round seasonal reliability.
- Month and weekday are derived from `FlightDate` (BTS convention: Monday=1 … Sunday=7).
- Odds-ratio confidence intervals use conventional statsmodels standard errors on
  up to 200,000 sampled rows. They do not adjust for clustering by date, airport,
  or repeated flights, so uncertainty may be understated. The prediction model uses
  weak L2 regularization (C=1e6); the odds-ratio fit is a separate unpenalized fit
  on the same feature specification.
