# Preliminary EDA: U.S. flight delays and cancellations

## Scope

- **Coverage:** 2025-01-01 through 2026-06-30
- **Flights:** 10,489,992
- **Reporting airlines:** 14
- **Origin airports:** 359
- **Directional routes:** 7,280

## Outcome overview

- 22.2% of eligible regular flights arrived
  at least 15 minutes late.
- The cancellation rate was 1.7% and the
  diversion rate was 0.3% across all flights.
- Among eligible regular flights, the mean nonnegative arrival delay was
  17.2 minutes. Among flights delayed at least
  15 minutes, the median was 42 minutes and
  the 90th percentile was 151 minutes.
- Arrival labels were unavailable for 2.0%
  of all rows, chiefly because cancelled and diverted flights are kept in the
  data and analyzed separately.

## Preliminary patterns

1. **Time:** The highest monthly arrival-delay rate was
   2025-07 (28.9%), versus
   2025-09 (16.6%) at the
   low end. This 18-month window contains only one complete calendar year, so
   the pattern is descriptive rather than a stable seasonal estimate.
2. **Scheduled departure time:** Risk rose from
   0001-0559 (9.4%) to
   1900-1959 (32.1%).
   This supports including scheduled departure block in the explorer.
3. **Airlines:** Among airlines with at least 100,000 records,
   F9 had the highest observed arrival-delay
   rate (27.4%), while
   DL had the lowest
   (19.1%).
4. **Origin airports:** Among the 30 highest-volume origins,
   DFW had the highest arrival-delay rate
   (28.2%) and
   SLC had the lowest
   (15.6%).
5. **Reported causes:** Cause fields were present for
   100.0% of eligible flights delayed at least
   15 minutes. Late aircraft contributed the largest share of reported
   cause minutes (39.2%).
   Multiple causes can contribute to one flight, so these are attributed
   minutes rather than mutually exclusive flight counts.

## Cancellation reasons

- Weather: 66.4% (118,759 flights)
- Carrier: 19.7% (35,335 flights)
- National airspace: 13.8% (24,740 flights)
- Security: 0.1% (124 flights)

## Output guide

- `figures/01_monthly_trends.png`: volume, arrival-delay rate, and cancellation
  rate by month.
- `figures/02_airline_comparison.png`: airline arrival-delay and cancellation
  rates with sample sizes.
- `figures/03_origin_airport_comparison.png`: arrival-delay rates for the 20
  busiest origin airports.
- `figures/04_schedule_heatmap.png`: arrival-delay rate by calendar month and
  scheduled departure block.
- `figures/05_reported_delay_causes.png`: shares of reported cause minutes.
- `figures/06_cancellation_reasons.png`: distribution of cancellation reasons.
- `tables/`: reusable aggregates for the future explorer and modeling work.

## Definitions and cautions

- Arrival-delay rates use noncancelled, nondiverted flights with observed
  `ArrDel15`; missing labels are never treated as on-time flights.
- Cancellation and diversion rates use all rows with valid outcome flags.
- Airport results describe flights departing each origin. Directional routes
  keep A→B separate from B→A.
- Rankings are unadjusted. Route, schedule, geography, and season mix differ
  among airlines and airports, so rankings should not be interpreted as causal
  effects or future guarantees.
- `WeatherDelay` is BTS-attributed delay, not direct weather observations.
- All scheduled time blocks are local to the airport; time-zone arithmetic is
  intentionally avoided.
