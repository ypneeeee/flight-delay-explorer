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
[DEVELOPMENT.md](DEVELOPMENT.md).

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
denominators. Data documentation is in [`data/`](data/); the combined parquet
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
holdout**. See the [regression notes](regression/README.md) for the shared model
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
| `regression/` | Shared logistic model specification and regression analysis |
| `analysis/` | Preliminary and focused EDA scripts |
| `scripts/` | Scaling benchmark and test-fixture builder |
| `data/` | Data dictionary, column mapping, and full-data download link |
| `reports/` | EDA reports, regression results, diagrams, milestone docs, test output |
| `tests/` | Data, model, presentation, and browser-parity tests |

## Data source

[BTS Airline On-Time Performance](https://www.transtats.bts.gov/ONTIME/) provides
the flight records. Delay-cause categories follow the
[BTS definitions](https://www.bts.gov/topics/airlines-and-airports/understanding-reporting-causes-flight-delays-and-cancellations).
