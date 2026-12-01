# Logistic Regression Component

Install:
pip install pandas scikit-learn statsmodels pyarrow

Run tests:
python -m unittest test_logistic_model -v

Run the midterm analysis from the repository root:
python -m regression.logistic_model --data full_data_25q1_26q2.parquet --out regression/reports/logistic

The analysis uses airline, origin, month, weekday, departure window and log-distance
to model arrival delay >=15 minutes among completed, non-diverted flights.
Its associations are not causal effects, and odds ratios are not probability ratios.

The website's training command uses `build_prediction_pipeline()` in this
module and saves its fitted encoding and estimator together:

```bash
python -m flight_explorer.train --data full_data_25q1_26q2.parquet
python3 -m http.server 8001 --bind 127.0.0.1 --directory docs
```

The default app training range covers more seasons than the original analysis.
Destination filters observed route options and supplies distance; it is not a
separate regression feature. Rankings therefore do not capture destination-specific
effects beyond distance, or route-specific airline/time interactions.

Existing `reports/logistic/*.csv` files predate the encoding correction and have
not been regenerated. Their AUC is about 0.611, which indicates modest discrimination;
the recorded model log loss is 0.505 versus 0.517 for a constant-rate baseline.
Rerun before treating these as results for the corrected code.

The midterm default trains on January–February and evaluates March. March is an
unseen month and is encoded as the training reference category; that evaluation
cannot establish a learned March effect or year-round seasonal reliability.
Both the prediction pipeline and association analysis derive month/weekday from
FlightDate, using the BTS weekday convention of Monday=1 through Sunday=7.

Odds-ratio confidence intervals use conventional statsmodels logistic regression
standard errors on up to 200,000 sampled rows. They do not adjust for clustering
by date, airport or repeated flights, so uncertainty may be understated. The
prediction model uses weak L2 regularization (C=1e6); the odds-ratio fit is a
separate unpenalized fit on the same feature specification.
