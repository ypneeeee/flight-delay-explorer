# Flight Delay Explorer

A UC San Diego DSC200 project that studies U.S. flight delays and cancellations
and turns the analysis into a practical travel comparison tool. Using Bureau of
Transportation Statistics (BTS) flight records, we explore how outcomes vary
across airlines, airports, seasons, and departure times, then estimate
arrival-delay risk with logistic regression.

**[Visit the live website](https://ypneeeee.github.io/flight-delay-explorer/)**

The explorer is a historical decision-support tool. It does not provide live
flight schedules, fares, seat availability, or guaranteed arrival times.

## Website features

1. Select an origin, destination, travel date, and preferred departure window.
2. Compare historically observed airline/window combinations with sufficient data.
3. Rank the **top 10 options** by estimated delay chance or historical
   cancellation rate, lowest first (cancellation-rate ties use delay chance).
4. Review sample sizes, cancellation rates, historical delay causes, and
   historical flight codes alongside predictions.
5. Follow airline links to official booking guidance, or download the results as CSV.

Filters and ranking preference are kept in the URL, so a comparison can be shared.

## Quick preview

No dataset or model is needed to browse the exported website:

```bash
git clone https://github.com/ypneeeee/flight-delay-explorer.git
cd flight-delay-explorer
python3 -m http.server 8001 --bind 127.0.0.1 --directory docs
```

Open <http://localhost:8001>, choose LAX → JFK, December 15, 2026, "Any time",
and click **Compare options**. Serve over HTTP; opening `index.html` through
`file://` cannot load the JSON data.

To reproduce the analysis, retrain the model, or run the tests, see
[Development](#development) below.

## Data and analysis

The project uses BTS airline on-time performance records for **January 2025 –
June 2026**: roughly **10.49 million flights**, **14 reporting airlines**,
**359 origin airports**, and **7,280 directional routes**.

- **[Preliminary EDA](reports/preliminary_eda/preliminary_eda.md):** overall
  outcomes, monthly trends, airline and airport comparisons, departure-time
  patterns, delay causes, and cancellation reasons.
- **[Focused EDA](reports/subset_eda/subset_eda.md):** quarter-level comparisons
  and separate origin/destination views for LAX and SAN.

For example, 22.2% of eligible completed, non-diverted flights arrived at least
15 minutes late, while 1.7% of all flights were cancelled. These use different
denominators. Data documentation is in [`reports/data/`](reports/data/); the combined parquet
file used for analysis and training is not needed to browse the website.

## Prediction model

A logistic regression estimates the probability of **arriving at least 15 minutes
late, given a completed, non-diverted flight**.

| Input | Role |
| --- | --- |
| Reporting airline | Categorical predictor |
| Origin airport | Categorical predictor |
| Travel month and weekday | Derived from the selected date |
| Scheduled departure window | Categorical predictor (BTS time blocks) |
| Distance | Log-transformed and standardized |
| Destination airport | Selects observed route options and distance; no separate coefficient |

Training uses flights through **March 31, 2026**, with an **April–June 2026
holdout**. See the [regression notes](analysis/README.md) for the shared model
specification and its limitations.

### Interpreting the results

- **Delay chance** is a model estimate for a completed, non-diverted flight.
- **Cancellation rate** is cancelled flights ÷ all historical flights for that
  route/airline/window. It is a historical rate, not a model prediction.
- **Completed samples** pool the whole historical period rather than matching the
  selected date. Options need at least 30 completed samples by default.
- **Historical delay causes** summarize past delayed flights (shares are of
  *reported delay minutes*, not flights). They do not explain why a future flight
  will be late and are **not model predictors**, since they are unknown before travel.

The model uses no live weather, operations, or timetable, and its associations
should not be read as causal effects.

## How the website works

The site is static HTML/CSS/JavaScript hosted on **GitHub Pages**; predictions run
in the visitor's browser. Python exports baseline model scores plus additive month
and weekday effects, and JavaScript applies the logistic function to reproduce the
fitted probabilities. Historical summaries are split into one small file per origin
airport, so a comparison only downloads the selected origin.

`website/` is the editable source; `docs/` is the **generated** publishing output
(`python -m flight_explorer.export_browser`). Commit both.

## Repository structure

| Path | Contents |
| --- | --- |
| `website/` | Editable site source: HTML, JavaScript (incl. browser scoring), styles, images |
| `docs/` | Generated website and aggregated data, published via GitHub Pages |
| `flight_explorer/` | Training, historical aggregation, reference scoring, browser export |
| `analysis/` | EDA scripts, logistic regression model (shared with the website), scaling benchmark, test-fixture builder |
| `reports/` | EDA reports, regression results, diagrams, M3 evidence (`reports/m3/`), test output, data dictionary and download link |
| `tests/` | Data, model, presentation, and browser-parity tests |

## Development

How to set up the environment, reproduce the analysis, retrain the model, regenerate the website, and run the tests.

### Environment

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

### Get the source data

Download the combined parquet ZIP from the
[full-data release](https://github.com/ypneeeee/flight-delay-explorer/releases/download/full-data/full_data_25q1_26q2.parquet.zip)
(the URL is also recorded in `reports/data/full_data_download`) and extract
`full_data_25q1_26q2.parquet` into the repository root. Access to the release may
be required. Rebuilding full-dataset summaries is memory-hungry: the scaling benchmark peaked at
about 10.9 GB RSS on the full file (see `reports/m3/performance_budget.md`).

### Run the analysis

```bash
python -m analysis.preliminary_eda --data full_data_25q1_26q2.parquet
python -m analysis.subset_eda --data full_data_25q1_26q2.parquet
python -m analysis.logistic_model --data full_data_25q1_26q2.parquet --out reports/regression
```

The EDA commands regenerate `reports/preliminary_eda/` and `reports/subset_eda/`;
the regression command writes metrics and odds ratios to `reports/regression/`.
The regression defaults (midterm analysis) differ from website training.

### Train and export the website model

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

### Publish

Commit and push the regenerated **entire `docs/` folder**, including added and
removed data files. GitHub Pages must publish from **`main` → `/docs`**
(a repository administrator manages this setting).

### Tests

```bash
python -m unittest discover -s tests -v
```

Tests cover feature construction, outcome denominators, historical-only cause
summaries, insufficient data, serialization, and browser/Python parity. The parity
test compares both ranking modes across months, weekdays, routes, and
departure-window filters (tolerance `1e-12`); it needs Node.js on `PATH` and
`artifacts/flight_model.joblib`, so on a fresh clone run the training command
first. Tests that need the full parquet, the model artifact, or Node skip
themselves when those are absent, which is what CI relies on.

Saved test logs live in [`reports/test_output/`](reports/test_output/).

### Methodology notes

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

## Data source

[BTS Airline On-Time Performance](https://www.transtats.bts.gov/ONTIME/) provides
the flight records. Delay-cause categories follow the
[BTS definitions](https://www.bts.gov/topics/airlines-and-airports/understanding-reporting-causes-flight-delays-and-cancellations).
