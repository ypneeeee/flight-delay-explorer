# Project Update Spec: Flight Delay Explorer

Team Members: Penny Yang, Tianyan Lin, Anduo Wang
Github Link: https://github.com/ypneeeee/flight-delay-explorer
Last Edited: Nov.20th, 2026

## 1. Introduciton
### 1.1 Background & Goal

Travelers on U.S. domestic flights have little easy-to-use information about which airlines, airports, and travel times are more likely to be delayed. The U.S. Bureau of Transportation Statistics (BTS) publishes flight-level records for domestic flights, but the raw data, over 10 million records from January 2025 through June 2026, is too large and detailed for everyday travelers to interpret. To keep the analysis feasible and focused, we clean and combine the monthly BTS data and filter it to flights departing from or arriving at Los Angeles International Airport (LAX) or San Diego International Airport (SAN). We compare historical arrival delay (15 minutes or more, the FAA standard) and cancellation rates across airlines, origin and destination airports, and travel times (month, season, and scheduled departure time), and present the results as visualizations and summary tables. These results describe historical trends and are not a guarantee of future flight performance.

## Inputs

The project uses the U.S. Bureau of Transportation Statistics’ **Reporting Carrier On-Time Performance** data for domestic flights. BTS publishes monthly CSV files in ZIP archives, which the project combines into a single Parquet file. [BTS dataset](https://www.transtats.bts.gov/TableInfo.asp?QO_fu146_anzr=b0-gvzr&gnoyr_VQ=FGJ)

The current dataset covers **January 2025 through June 2026** and contains **10,489,992 rows × 41 columns**. Each row represents one reported flight, and the columns include 38 original BTS fields and 3 derived arrival-delay indicators. The dataset could expand back to **October 1987**, the earliest available month, for **465 months** of data through June 2026. [BTS download archive](https://transtats.bts.gov/PREZIP/)

## Outputs
# Expected Project Outputs

## 1. Prepared Flight Dataset

### Main data file

- **File:** `full_data_25q1_26q2.parquet`
- **Coverage:** January 2025–June 2026.
- **Size:** 10,489,992 rows × 41 columns.
- **Unit of observation:** One reported flight record.
- **Scope:** All airports, routes, and reporting airlines present in the selected BTS monthly datasets.

The dataset contains 38 selected BTS fields covering:
- Calendar dates and scheduled departure/arrival times.
- Reporting airline and flight identifiers.
- Origin/destination airports and cities.
- Scheduled and actual elapsed time.
- Departure and arrival delays.
- Cancellation and diversion outcomes.
- Reported delay causes.
- Flight distance.

Three additional columns are derived from `ArrDelayMinutes`:
- `ArrDelayGE15`: Whether arrival delay is at least 15 minutes.
- `ArrDelayGE30`: Whether arrival delay is at least 30 minutes.
- `ArrDelayGE45`: Whether arrival delay is at least 45 minutes.

Missing arrival-delay values remain missing in these derived indicators. Cancellation, diversion, and unusual records are retained.

### Supporting documentation

- **`data_dictionary.xlsx`:** Field definitions, types, units, missing-value explanations, analysis uses, target definitions, and prediction-time cautions. Dataset-specific statistics should reflect the full 18-month release.

## 2. Exploratory Data Analysis

<!-- To be completed by the teammate responsible for EDA. -->

## 3. Historical Flight Delay Risk Planner — Proposed Output

### User inputs

The planner will allow users to specify:
- Origin airport.
- Destination airport.
- Optional month.
- Optional day of the week.
- Optional scheduled departure-time block.
- Optional reporting airline.

### Results table

The planner will return historical comparisons for matching airline and scheduled departure-time-block combinations.

Each result row will contain:

| Column | Meaning |
|---|---|
| `Origin` | Selected origin airport. |
| `Dest` | Selected destination airport. |
| `Reporting_Airline` | Reporting carrier represented by the historical records. |
| `DepTimeBlk` | Scheduled local departure-time block. |
| `historical_flight_count` | Number of matching historical flight records. |
| TBC | TBC

## Definitions and rules
Every decision someone could reasonably make differently: how things are calculated, what counts as invalid, what happens to missing values, units, time zones.

## Acceptance criteria
How you will know it's done. Each one should be something a test or a quick check can confirm, e.g. "cash tips are missing (NaN), not 0", rather than "the output is clean".

## Performance budget
How much data, how fast, and how much memory, e.g. "a 7-million-row month in under a minute and 4 GB".

## Out of scope
What it should *not* do (yet).

## Open questions
Decisions you haven't made yet. Ask the agent to add to this list rather than guessing.
