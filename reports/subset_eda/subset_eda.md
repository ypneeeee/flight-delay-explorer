# Focused EDA: quarters and LAX and SAN

## Scope and definitions

This analysis uses all records in the full dataset but reports two bounded
views: calendar year-quarter groups and flights associated with LAX and SAN.
Each row remains one reported flight.

- Arrival-delay rates use noncancelled, nondiverted flights with observed
  `ArrDel15`; missing labels are not treated as on time.
- Cancellation and diversion rates use all records with valid flags.
- Origin and destination views are kept separate because they answer different
  questions.
- Airline comparisons require at least 2,000 flights for the
  airline at that origin airport.
- Scheduled departure-time rates require at least
  500 eligible flights in the airport-time block; smaller
  cells are displayed as unavailable.

## Quarter-level findings

- **2025 Q2** had the highest quarter-level arrival-delay rate
  at **23.9%**.
- **2025 Q1** had the lowest at
  **19.7%**.
- The data cover six consecutive quarters, but only 2025 contains all four
  quarters. Year-over-year conclusions should compare matching quarters.

## Selected-airport findings

- **LAX as destination:** 283,787 flights; 19.1% delayed at least 15 minutes; 0.9% cancelled.
- **SAN as destination:** 146,328 flights; 24.6% delayed at least 15 minutes; 1.0% cancelled.
- **LAX as origin:** 283,775 flights; 18.5% delayed at least 15 minutes; 0.8% cancelled.
- **SAN as origin:** 146,334 flights; 21.7% delayed at least 15 minutes; 1.1% cancelled.

Among the selected origins, **SAN** had the higher
unadjusted arrival-delay rate (21.7%),
while **LAX** had the lower rate
(18.5%). This is not an isolated airport
effect because airline, route, and departure-time mixes differ.

## Direct routes

- **LAX→SAN:** 3,604 flights; 13.2% arrival-delay rate; 0.7% cancellation rate.
- **SAN→LAX:** 3,604 flights; 11.2% arrival-delay rate; 0.6% cancellation rate.

## Reported causes among delayed regular flights

- **LAX:** Carrier contributed the largest share of reported cause minutes (39.2%).
- **SAN:** Late aircraft contributed the largest share of reported cause minutes (47.1%).

Cause minutes can be split across categories for one flight. They are reported
attributions, not direct weather measurements or causal estimates.

## Output guide

- `figures/01_quarterly_outcomes.png`: quarter-level volume and outcome rates.
- `figures/02_airport_quarterly_delay.png`: quarterly delay rates by origin.
- `figures/03_airport_summary.png`: origin and destination comparisons.
- `figures/04_airline_by_airport.png`: airlines meeting the volume threshold.
- `figures/05_departure_time_by_airport.png`: scheduled-time comparison.
- `figures/06_delay_causes_by_airport.png`: reported cause-minute composition.
- `tables/`: exact aggregate values behind every figure.

## Limitations

- These are exploratory historical associations, not causal effects or future
  guarantees.
- Six quarters are insufficient to establish a recurring long-term seasonal
  cycle.
- Later modeling should adjust airport comparisons for airline, route,
  schedule, calendar, and other available flight characteristics.

## Method reference

Kassis, T., Agarwal, V., He, Y., Patel, D., & Brueckner, A. M. (2026).
*Scientific Agent Skills: A Library of Procedural Knowledge for Research
Agents*. arXiv:2609.00065. https://doi.org/10.48550/arXiv.2609.00065
