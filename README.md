# flight-delay-explorer
UCSD DSC200 project analyzing past U.S. flight delay on carriers, airports, quarters, and incidents using Bureau of Transportation Statistics data. Aim to create a flight delay explorer for user to gather past flight summaries to better purchase and avoid delay as references.

## Traveler website

The published website is entirely static. JavaScript scores the saved logistic
model in the browser, with historical summaries downloaded by origin. No Python
server, API hosting, or frontend build tools are needed by visitors.

Preview the exported website from the repository root:

```bash
python app.py
```

Open http://localhost:8001. The `docs/` folder is the complete publishable website;
GitHub Pages can serve it from the `main` branch's `/docs` folder.

To update the data/model, install `requirements.txt`, train with the desired
coverage, then regenerate the browser export:

```bash
python -m flight_explorer.train --data full_data_25q1_26q2.parquet --top-origins 0
python -m flight_explorer.export_browser
```

After editing `website/`, `styles/`, or the background image, rerun the export
command too. Commit the regenerated `docs/` files to publish updates. The export
reuses the fitted preprocessing and coefficients, without retraining. It contains
aggregated historical summaries and baseline model scores, never individual
flight records or the original parquet. These exported values are public.
Origin files use content hashes to keep caches consistent when data changes.

Python remains the training and reference-scoring environment. The browser
export is tested against its probabilities and rankings within 1e-12. Keep the
same dependency versions for training and exporting; load only trusted joblib files.

The default scope is the ten busiest origins in the training period, with history
from January 2025 through March 2026 and an April–June 2026 holdout. Training uses
a reproducible sample of up to 300,000 completed flights; evaluation uses up to
100,000 holdout flights. Lookup counts use **all** historical flights in the
selected scope through the cutoff, before sampling. Use `--top-origins 0` for all
origins. Other options: `--start`, `--end`, `--cutoff`, `--max-train-rows` and
`--min-samples` (default 30 completed observations per option).

Travelers choose airport codes, a date and a local departure window. Results rank
historically observed combinations by estimated probability of arriving at least
15 minutes late, conditional on completing a non-diverted flight. Cancellation
rates use cancelled flights divided by all historical flights for that option.
Sample sizes pool months and weekdays across the historical period; they are not
the sample size for the requested date. Historical options do not establish
current service or seat availability. Sparse routes/windows and months absent
from training receive an insufficient-data message. Selected filters are stored
in the app URL for revisiting or sharing comparisons.

The app gets its fitted pipeline from
`regression/logistic_model.py::build_prediction_pipeline`, using the regression
feature specification: airline, origin, month, weekday, departure window and
log-distance. Destination selects route options and their distance, but has no
separate model coefficient. Training/serving share the saved fitted encoder.
The app trains over a longer period than the original midterm analysis, so its
coefficients and metrics must be evaluated separately. Existing CSV reports
predate the encoding fix and should be rerun before being cited as current.

Run the integration checks:

```bash
python -m unittest discover -s tests -v
python -m unittest discover -s regression -v
```

Tests check serialization, date features, denominators, insufficient data and
probability/ranking parity between direct scoring and the website API.
For a notebook comparison, use a route covered by the bundle:

```python
from flight_explorer.model import load_artifact, rank_options

bundle = load_artifact()
ranked = rank_options(bundle, "LAX", "JFK", "2026-12-15")
if ranked.empty:
    raise ValueError("Choose a route with sufficient historical data")
direct = bundle["pipeline"].predict_proba(ranked)[:, 1]
assert (abs(direct - ranked["delay_probability"]) < 1e-12).all()
```

## Historical causes and ranked results

Results show at most ten options. The first three use progressively smaller
emphasis, and full airline names link to official booking or partner guidance.
Times are displayed in AM/PM while the model still receives the original BTS codes.

Cause summaries are descriptive and never passed into the regression. For each
route/airline/departure-window combination, the leading cause is determined from
the summed minutes across CarrierDelay, WeatherDelay, NASDelay, SecurityDelay and
LateAircraftDelay. Its share is a percentage of **reported delay minutes**, not
flights. Only completed, non-diverted flights with arrival delay >=15 minutes,
complete nonnegative cause values and positive total reported minutes contribute.
At least 30 such flights are required; otherwise the cause is marked insufficient.
Ties are labeled explicitly. NAS can include non-extreme weather, so the extreme
weather category is not a complete measure of all weather impacts.

New training exports these summaries automatically. To add them to an existing
bundle without refitting or changing its airport coverage:

```bash
python -m flight_explorer.causes --data full_data_25q1_26q2.parquet
```

This streams the source parquet and uses only the bundle's historical date range.
The results download contains the same top ten options shown in the app.



