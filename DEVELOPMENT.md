# Development guide

How to set up the environment, reproduce the analysis, retrain the model,
regenerate the website, and run the tests. For an overview of the project, see
the [README](README.md).

## Environment

The tested environment is **CPython 3.9.6**; **Node.js 24.22.1** is needed only
for the browser parity tests. `requirements.txt` pins every Python package
(including EDA plotting and query packages) with exact `==` versions; use them
when reproducing the saved model, since other Python versions may change package
compatibility.

```bash
python3.9 -m venv .venv
source .venv/bin/activate        # Windows: py -3.9 -m venv .venv; .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

`statsmodels` is optional and not installed by `requirements.txt`; without it,
odds-ratio confidence intervals are unavailable. The website probability model
does not depend on it.

## Get the source data

Download the combined parquet ZIP from the
[full-data release](https://github.com/ypneeeee/flight-delay-explorer/releases/download/full-data/full_data_25q1_26q2.parquet.zip)
(the URL is also recorded in `reports/data/full_data_download`) and extract
`full_data_25q1_26q2.parquet` into the repository root. Access to the release may
be required. Rebuilding full-dataset summaries can need substantial memory and time.

## Run the analysis

```bash
python -m analysis.preliminary_eda --data full_data_25q1_26q2.parquet
python -m analysis.subset_eda --data full_data_25q1_26q2.parquet
python -m regression.logistic_model --data full_data_25q1_26q2.parquet --out reports/regression
```

The EDA commands regenerate `reports/preliminary_eda/` and `reports/subset_eda/`;
the regression command writes metrics and odds ratios to `reports/regression/`.
The regression defaults (midterm analysis) differ from website training.

## Train and export the website model

```bash
python -m flight_explorer.train --data full_data_25q1_26q2.parquet --top-origins 0
python -m flight_explorer.export_browser
```

Training writes `artifacts/flight_model.joblib`. By default it samples up to
300,000 eligible historical flights for training and 100,000 holdout flights for
evaluation; historical lookup counts use *all* flights in scope before sampling.
Without `--top-origins 0` it uses only the ten busiest origins. Exporting reads the
bundle and regenerates `docs/` without refitting. Use compatible dependency
versions for both steps, and load only trusted joblib files.

After changing anything in `website/` (HTML, JS, `styles/`, `sunsetview.png`),
run the export again; retraining is only needed when the data changes.

Optional enrichment of an existing bundle, without refitting:

```bash
python -m flight_explorer.causes --data full_data_25q1_26q2.parquet        # delay-cause summaries
python -m flight_explorer.flight_codes --data full_data_25q1_26q2.parquet  # historical flight codes
python -m flight_explorer.export_browser
```

Flight codes combine the reporting airline with `Flight_Number_Reporting_Airline`
(e.g. `AA1`), grouped by route, airline, and departure window. They do not
establish a current schedule or identify the marketing codeshare number.

## Publish

Commit and push the regenerated **entire `docs/` folder**, including added and
removed data files. GitHub Pages must publish from **`main` → `/docs`**
(a repository administrator manages this setting).

## Tests

```bash
python -m unittest discover -s tests -v
python -m unittest discover -s regression -v
```

Tests cover feature construction, outcome denominators, historical-only cause
summaries, insufficient data, serialization, and browser/Python parity. The parity
test compares both ranking modes across months, weekdays, routes, and
departure-window filters (tolerance `1e-12`); it needs Node.js on `PATH` and
`artifacts/flight_model.joblib`, so on a fresh clone run the training command
first. Tests that need the full parquet, the model artifact, or Node skip
themselves when those are absent, which is what CI relies on.

Saved test logs live in [`reports/test_output/`](reports/test_output/).

## Methodology notes

- **Delay causes.** Summaries use `CarrierDelay`, `WeatherDelay`, `NASDelay`,
  `SecurityDelay`, and `LateAircraftDelay`. The leading cause is the one with the
  most summed reported minutes, and its share is a percentage of reported delay
  minutes, not flights. Only completed, non-diverted flights delayed ≥15 minutes
  with complete, nonnegative cause reports and positive total minutes contribute;
  at least 30 such reports are required, otherwise the site shows "insufficient
  cause data". The aviation-system (NAS) category can include non-extreme weather.
- **No leakage.** Cause columns are not predictors: their realized values are
  unavailable before travel and would leak outcome information.
- **Insufficient data.** Routes and windows with too little history, and months
  absent from training, show an insufficient-data message instead of a prediction.
- **What is public.** Exported model values and aggregated history are published;
  the original flight-level parquet is not part of the website export.
