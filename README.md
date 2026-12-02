# Flight Delay Explorer

Flight Delay Explorer is a UC San Diego DSC200 project that studies U.S. flight
delays and cancellations and turns historical analysis into a practical travel
comparison tool. Using Bureau of Transportation Statistics (BTS) flight records,
we explore how outcomes vary across airlines, airports, seasons, and departure
times, then estimate arrival-delay risk with logistic regression.

**[Visit the live website](https://ypneeeee.github.io/flight-delay-explorer/)**

## Project goals

- Explore patterns in arrival delays, cancellations, and reported delay causes.
- Compare airline and departure-time performance while keeping sample sizes and
  outcome definitions explicit.
- Build a reproducible model using information available before departure.
- Help travelers compare historically observed options for a route and date.

The explorer is a historical decision-support tool. It does not provide live
flight schedules, fares, seat availability, or guaranteed arrival times.

## Data and exploratory analysis

The project uses BTS U.S. airline on-time performance records covering
**January 2025 through June 2026**. The preliminary analysis reports approximately
**10.49 million flights**, **14 reporting airlines**, **359 origin airports**, and
**7,280 directional routes**. These describe the full analysis dataset; model and
website coverage depend on historical availability and minimum sample requirements.

The data include airports, reporting airline, flight date, scheduled departure
window, distance, arrival-delay labels, cancellation and diversion flags, and
reported minutes attributed to different delay causes.

The analysis has two complementary views:

- **[Preliminary EDA](reports/preliminary_eda/preliminary_eda.md):** overall outcomes,
  monthly trends, airline and origin-airport comparisons, departure-time patterns,
  reported delay causes, and cancellation reasons.
- **[Focused EDA](reports/subset_eda/subset_eda.md):** quarter-level comparisons and
  separate origin/destination views for LAX and SAN, including airline and
  departure-window performance.

For example, the preliminary analysis reports that 22.2% of eligible completed,
non-diverted flights arrived at least 15 minutes late, while 1.7% of all flights
were cancelled. These measures use different denominators. The reports discuss
sample thresholds and the limits of interpreting an 18-month observation period.

Data documentation and download information are in `data/`. The combined source
file used by the analysis and training commands is
`full_data_25q1_26q2.parquet`; it is not required to browse the published website.

## Prediction model

The website uses a logistic regression model to estimate the probability of
**arriving at least 15 minutes late, conditional on completing a non-diverted
flight**. The fitted preprocessing and estimator are saved together so training
and inference use consistent encodings.

| Input | Role |
| --- | --- |
| Reporting airline | Categorical predictor |
| Origin airport | Categorical predictor |
| Travel month and weekday | Derived from the selected date |
| Scheduled departure window | Categorical predictor using BTS time blocks |
| Distance | Log-transformed and standardized |
| Destination airport | Selects observed route options and distance; no separate model coefficient |

The shared model specification lives in `regression/logistic_model.py`.
Website training uses historical flights through **March 31, 2026**, with an
**April–June 2026 holdout**. By default, training samples up to 300,000 eligible
historical flights and evaluation samples up to 100,000 holdout flights.
Historical lookup counts use all flights in the selected historical scope before
sampling. The training command defaults to the ten busiest origins; pass
`--top-origins 0` to rebuild with all origins.

The website training period differs from the original midterm regression
analysis. Its metrics and coefficients must be evaluated separately. Existing
regression CSV reports predate an encoding correction and should be regenerated
before being cited as current model results. See the
[regression documentation](regression/README.md) for analysis details and limitations.

## Website features

1. Select an origin, destination, travel date, and preferred departure window.
2. Compare historically observed airline/window combinations with sufficient data.
3. Rank the **top 10 options** by either estimated delay chance or historical
   cancellation rate, lowest first. Cancellation-rate ties use delay chance.
4. Review completed-flight sample sizes, cancellation rates, and historical
   reported delay causes alongside predictions.
5. Review historical reporting-carrier flight codes after each airline link. Multiple
   codes can share a row; confirm the exact operating flight with the airline.
6. Follow airline-name links to official booking or partner guidance, or download
   the displayed results as CSV.

The first three options receive progressively stronger visual emphasis. Departure
times are shown in AM/PM and are local to the origin airport. Selected filters and
ranking preference are preserved in the URL for sharing or revisiting a comparison.
Routes and windows with too little history, and months absent from training,
receive an insufficient-data message.

### Interpreting the results

- **Delay chance** is a model estimate for a completed, non-diverted flight.
- **Cancellation rate** is cancelled flights divided by all historical flights for
  that route/airline/window. It is a historical rate, not a separate prediction model.
- **Completed samples** pool the historical period, rather than matching only the
  selected date, month, or weekday. Options require at least 30 completed samples
  by default.
- **Historical delay causes** summarize past delayed flights. They do not explain
  why a particular future flight will be late.

Cause summaries use `CarrierDelay`, `WeatherDelay`, `NASDelay`, `SecurityDelay`,
and `LateAircraftDelay`. The leading cause is determined by summed reported
minutes, and its share is a percentage of **reported delay minutes**, not flights.
Only completed, non-diverted flights delayed at least 15 minutes with complete,
nonnegative cause reports and positive total reported minutes contribute. At
least 30 such reports are required; otherwise the result shows insufficient
cause data. The aviation-system category can include non-extreme weather.

These cause columns are **not predictors**: their realized values are unavailable
before travel and would leak outcome information into a booking-time model.
The model also does not use live weather, current operations, or a timetable.
Its associations should not be interpreted as causal effects.

## How the website works

The live site is a static HTML/CSS/JavaScript website hosted on **GitHub Pages**.
Predictions run in the visitor's browser; no Python application server is needed.

Python exports baseline model scores for historical options plus additive month
and weekday effects from the existing fitted pipeline. JavaScript combines these
and applies the logistic function to reproduce its probabilities. Historical
summaries are stored in compact files by origin, so a comparison downloads only
the selected origin's data. Exported model values and aggregated history are
public; the original flight-level parquet is not part of the website export.

`website/` and `styles/` are editable sources. `docs/` is the generated,
self-contained publishing output. Keep both: editing sources requires
regenerating the output before deployment.

## Reproduce and update the project

For analysis, training, or exporting, use Python 3.10 or newer and install the
project dependencies:

```bash
python -m pip install -r requirements.txt
```

Provide the combined source parquet at the repository root, or pass its path with
`--data`. Train with all origins and export the fitted bundle for the browser:

```bash
python -m flight_explorer.train --data full_data_25q1_26q2.parquet --top-origins 0
python -m flight_explorer.export_browser
```

Training writes `artifacts/flight_model.joblib`. Exporting reads that bundle and
regenerates `docs/` without refitting the model. Use compatible dependency versions
for training and exporting, and load only trusted joblib files.

After changing `website/`, `styles/`, or `sunsetview.png`, run the export command
again. If only the design changes, retraining is unnecessary. Updating historical
data requires rebuilding the bundle and then exporting again.

To add cause summaries to an existing bundle without refitting its model:

```bash
python -m flight_explorer.causes --data full_data_25q1_26q2.parquet
python -m flight_explorer.export_browser
```

### Publish updates

Commit and push the regenerated **entire `docs/` folder**, including additions and
removals of data files. GitHub Pages must be configured to publish from
**`main` → `/docs`**. Repository administrators manage this setting. No local server
needs to remain running after publication.

### Validation

```bash
python -m unittest discover -s tests -v
python -m unittest discover -s regression -v
```

Tests cover feature construction, outcome denominators, historical-only cause
summaries, insufficient data, serialization, and browser/Python parity. Browser
parity checks require Node.js and the saved model bundle. They compare both ranking
modes across months, weekdays, routes, and departure-window filters, with a
probability tolerance of `1e-12`.

## Repository structure

| Path | Contents |
| --- | --- |
| `analysis/` | Preliminary and focused exploratory analysis scripts |
| `reports/` | EDA reports, figures, tables, and architecture diagrams |
| `data/` | Data dictionary, column mapping, and download information |
| `regression/` | Shared logistic model specification and regression analysis |
| `flight_explorer/` | Training, historical aggregation, reference scoring, and browser export |
| `website/` | Editable HTML and JavaScript, including browser scoring |
| `styles/` | Website theme and responsive styling |
| `docs/` | Generated website and aggregated data published through GitHub Pages |
| `tests/` | Data, model, presentation, and browser parity checks |
| `artifacts/` | Locally generated fitted model bundle |

## Data source

[Bureau of Transportation Statistics — Airline On-Time Performance](https://www.transtats.bts.gov/ONTIME/)
provides the underlying flight records. Reported cause categories follow
[BTS delay and cancellation definitions](https://www.bts.gov/topics/airlines-and-airports/understanding-reporting-causes-flight-delays-and-cancellations).

To enrich an existing bundle with historical flight codes without refitting:

```bash
python -m flight_explorer.flight_codes --data full_data_25q1_26q2.parquet
python -m flight_explorer.export_browser
```

Codes combine the reporting airline with `Flight_Number_Reporting_Airline`
(e.g. `AA1`). They use the bundle's historical date range and are grouped by
route, airline and departure window. They do not establish a current schedule
or identify the marketing codeshare flight number.
