"""Preliminary exploratory analysis for the Flight Delay Risk Explorer.

This script aggregates the Parquet dataset with DuckDB and only materializes
small result tables in pandas. Run it from any working directory:

    .venv/bin/python analysis/preliminary_eda.py

Optional arguments:

    --data path/to/file.parquet
    --output path/to/output_directory
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(PROJECT_ROOT / ".tmp" / "matplotlib"))
os.environ.setdefault("MPLBACKEND", "Agg")

import duckdb
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


ARRIVAL_ELIGIBLE = (
    "Cancelled = 0 AND Diverted = 0 AND ArrDel15 IS NOT NULL"
)
CAUSE_COLUMNS = [
    "CarrierDelay",
    "WeatherDelay",
    "NASDelay",
    "SecurityDelay",
    "LateAircraftDelay",
]
CAUSE_LABELS = {
    "CarrierDelay": "Carrier",
    "WeatherDelay": "Weather",
    "NASDelay": "National airspace",
    "SecurityDelay": "Security",
    "LateAircraftDelay": "Late aircraft",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data",
        type=Path,
        default=PROJECT_ROOT / "full_data_25q1_26q2.parquet",
        help="Input Parquet file.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "reports" / "preliminary_eda",
        help="Directory for the report, tables, and figures.",
    )
    return parser.parse_args()


def sql_path(path: Path) -> str:
    """Escape a local path for use inside a DuckDB string literal."""
    return str(path.resolve()).replace("'", "''")


def save_table(frame: pd.DataFrame, name: str, table_dir: Path) -> pd.DataFrame:
    frame.to_csv(table_dir / f"{name}.csv", index=False)
    return frame


def percent(value: float) -> str:
    return f"{value:.1f}%"


def count_text(value: int) -> str:
    return f"{int(value):,}"


def build_report(
    output_path: Path,
    overview: pd.Series,
    airline: pd.DataFrame,
    airport: pd.DataFrame,
    monthly: pd.DataFrame,
    dep_block: pd.DataFrame,
    cause: pd.DataFrame,
    cancellation_reason: pd.DataFrame,
    severity: pd.Series,
) -> None:
    stable_airlines = airline.query("flight_count >= 100000")
    highest_airline = stable_airlines.loc[stable_airlines["arr_delay_15_rate_pct"].idxmax()]
    lowest_airline = stable_airlines.loc[stable_airlines["arr_delay_15_rate_pct"].idxmin()]
    busiest_airports = airport.nlargest(30, "flight_count")
    highest_airport = busiest_airports.loc[busiest_airports["arr_delay_15_rate_pct"].idxmax()]
    lowest_airport = busiest_airports.loc[busiest_airports["arr_delay_15_rate_pct"].idxmin()]
    highest_month = monthly.loc[monthly["arr_delay_15_rate_pct"].idxmax()]
    lowest_month = monthly.loc[monthly["arr_delay_15_rate_pct"].idxmin()]
    highest_block = dep_block.loc[dep_block["arr_delay_15_rate_pct"].idxmax()]
    lowest_block = dep_block.loc[dep_block["arr_delay_15_rate_pct"].idxmin()]
    top_cause = cause.loc[cause["share_of_reported_cause_minutes_pct"].idxmax()]

    cancellation_lines = "\n".join(
        f"- {row.reason}: {percent(row.share_of_cancellations_pct)} "
        f"({count_text(row.cancelled_flights)} flights)"
        for row in cancellation_reason.itertuples(index=False)
    )

    report = f"""# Preliminary EDA: U.S. flight delays and cancellations

## Scope

- **Coverage:** {overview.min_date:%Y-%m-%d} through {overview.max_date:%Y-%m-%d}
- **Flights:** {count_text(overview.flight_count)}
- **Reporting airlines:** {int(overview.airline_count)}
- **Origin airports:** {int(overview.origin_airport_count)}
- **Directional routes:** {count_text(overview.route_count)}

## Outcome overview

- {percent(overview.arr_delay_15_rate_pct)} of eligible regular flights arrived
  at least 15 minutes late.
- The cancellation rate was {percent(overview.cancellation_rate_pct)} and the
  diversion rate was {percent(overview.diversion_rate_pct)} across all flights.
- Among eligible regular flights, the mean nonnegative arrival delay was
  {overview.mean_arr_delay_minutes:.1f} minutes. Among flights delayed at least
  15 minutes, the median was {severity['p50_delayed_minutes']:.0f} minutes and
  the 90th percentile was {severity['p90_delayed_minutes']:.0f} minutes.
- Arrival labels were unavailable for {percent(overview.arrival_label_missing_pct)}
  of all rows, chiefly because cancelled and diverted flights are kept in the
  data and analyzed separately.

## Preliminary patterns

1. **Time:** The highest monthly arrival-delay rate was
   {highest_month.month} ({percent(highest_month.arr_delay_15_rate_pct)}), versus
   {lowest_month.month} ({percent(lowest_month.arr_delay_15_rate_pct)}) at the
   low end. This 18-month window contains only one complete calendar year, so
   the pattern is descriptive rather than a stable seasonal estimate.
2. **Scheduled departure time:** Risk rose from
   {lowest_block.DepTimeBlk} ({percent(lowest_block.arr_delay_15_rate_pct)}) to
   {highest_block.DepTimeBlk} ({percent(highest_block.arr_delay_15_rate_pct)}).
   This supports including scheduled departure block in the explorer.
3. **Airlines:** Among airlines with at least 100,000 records,
   {highest_airline.Reporting_Airline} had the highest observed arrival-delay
   rate ({percent(highest_airline.arr_delay_15_rate_pct)}), while
   {lowest_airline.Reporting_Airline} had the lowest
   ({percent(lowest_airline.arr_delay_15_rate_pct)}).
4. **Origin airports:** Among the 30 highest-volume origins,
   {highest_airport.Origin} had the highest arrival-delay rate
   ({percent(highest_airport.arr_delay_15_rate_pct)}) and
   {lowest_airport.Origin} had the lowest
   ({percent(lowest_airport.arr_delay_15_rate_pct)}).
5. **Reported causes:** Cause fields were present for
   {percent(overview.cause_coverage_pct)} of eligible flights delayed at least
   15 minutes. {top_cause.cause} contributed the largest share of reported
   cause minutes ({percent(top_cause.share_of_reported_cause_minutes_pct)}).
   Multiple causes can contribute to one flight, so these are attributed
   minutes rather than mutually exclusive flight counts.

## Cancellation reasons

{cancellation_lines}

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
"""
    output_path.write_text(report, encoding="utf-8")


def main() -> None:
    args = parse_args()
    data_path = args.data.resolve()
    output_dir = args.output.resolve()
    table_dir = output_dir / "tables"
    figure_dir = output_dir / "figures"
    table_dir.mkdir(parents=True, exist_ok=True)
    figure_dir.mkdir(parents=True, exist_ok=True)
    (PROJECT_ROOT / ".tmp" / "matplotlib").mkdir(parents=True, exist_ok=True)

    if not data_path.exists():
        raise FileNotFoundError(f"Dataset not found: {data_path}")

    con = duckdb.connect()
    source = f"read_parquet('{sql_path(data_path)}')"

    schema = con.execute(f"DESCRIBE SELECT * FROM {source}").df()
    save_table(schema, "schema", table_dir)

    columns = schema["column_name"].tolist()
    null_expressions = ",\n".join(
        f'SUM(CASE WHEN "{column}" IS NULL THEN 1 ELSE 0 END) AS "{column}"'
        for column in columns
    )
    null_wide = con.execute(f"SELECT {null_expressions} FROM {source}").df()
    row_count = int(con.execute(f"SELECT COUNT(*) FROM {source}").fetchone()[0])
    missingness = (
        null_wide.T.rename(columns={0: "missing_count"})
        .rename_axis("column")
        .reset_index()
    )
    missingness["missing_pct"] = missingness["missing_count"] / row_count * 100
    missingness = missingness.sort_values("missing_pct", ascending=False)
    save_table(missingness, "missingness", table_dir)

    overview = con.execute(
        f"""
        SELECT
            COUNT(*) AS flight_count,
            MIN(FlightDate) AS min_date,
            MAX(FlightDate) AS max_date,
            COUNT(DISTINCT Reporting_Airline) AS airline_count,
            COUNT(DISTINCT Origin) AS origin_airport_count,
            COUNT(DISTINCT Origin || '→' || Dest) AS route_count,
            100 * AVG(Cancelled) FILTER (WHERE Cancelled IN (0, 1))
                AS cancellation_rate_pct,
            100 * AVG(Diverted) FILTER (WHERE Diverted IN (0, 1))
                AS diversion_rate_pct,
            100 * AVG(ArrDel15) FILTER (WHERE {ARRIVAL_ELIGIBLE})
                AS arr_delay_15_rate_pct,
            AVG(ArrDelayMinutes) FILTER (
                WHERE Cancelled = 0 AND Diverted = 0
                  AND ArrDelayMinutes IS NOT NULL
            ) AS mean_arr_delay_minutes,
            100 * AVG(CASE WHEN ArrDel15 IS NULL THEN 1 ELSE 0 END)
                AS arrival_label_missing_pct,
            100 * COUNT(*) FILTER (
                WHERE Cancelled = 0 AND Diverted = 0 AND ArrDel15 = 1
                  AND ({' OR '.join(f'{c} IS NOT NULL' for c in CAUSE_COLUMNS)})
            ) / NULLIF(COUNT(*) FILTER (
                WHERE Cancelled = 0 AND Diverted = 0 AND ArrDel15 = 1
            ), 0) AS cause_coverage_pct
        FROM {source}
        """
    ).df().iloc[0]
    save_table(overview.to_frame().T, "overview", table_dir)

    monthly = con.execute(
        f"""
        SELECT
            STRFTIME(FlightDate, '%Y-%m') AS month,
            COUNT(*) AS flight_count,
            100 * AVG(ArrDel15) FILTER (WHERE {ARRIVAL_ELIGIBLE})
                AS arr_delay_15_rate_pct,
            100 * AVG(Cancelled) FILTER (WHERE Cancelled IN (0, 1))
                AS cancellation_rate_pct,
            100 * AVG(Diverted) FILTER (WHERE Diverted IN (0, 1))
                AS diversion_rate_pct
        FROM {source}
        GROUP BY 1
        ORDER BY 1
        """
    ).df()
    save_table(monthly, "monthly_performance", table_dir)

    airline = con.execute(
        f"""
        SELECT
            Reporting_Airline,
            COUNT(*) AS flight_count,
            COUNT(*) FILTER (WHERE {ARRIVAL_ELIGIBLE}) AS arrival_eligible_count,
            100 * AVG(ArrDel15) FILTER (WHERE {ARRIVAL_ELIGIBLE})
                AS arr_delay_15_rate_pct,
            AVG(ArrDelayMinutes) FILTER (
                WHERE Cancelled = 0 AND Diverted = 0
                  AND ArrDelayMinutes IS NOT NULL
            ) AS mean_arr_delay_minutes,
            100 * AVG(Cancelled) FILTER (WHERE Cancelled IN (0, 1))
                AS cancellation_rate_pct,
            100 * AVG(Diverted) FILTER (WHERE Diverted IN (0, 1))
                AS diversion_rate_pct
        FROM {source}
        WHERE Reporting_Airline IS NOT NULL
        GROUP BY 1
        ORDER BY arr_delay_15_rate_pct DESC
        """
    ).df()
    save_table(airline, "airline_performance", table_dir)

    airport = con.execute(
        f"""
        SELECT
            Origin,
            ANY_VALUE(OriginCityName) AS origin_city,
            COUNT(*) AS flight_count,
            COUNT(*) FILTER (WHERE {ARRIVAL_ELIGIBLE}) AS arrival_eligible_count,
            100 * AVG(ArrDel15) FILTER (WHERE {ARRIVAL_ELIGIBLE})
                AS arr_delay_15_rate_pct,
            100 * AVG(Cancelled) FILTER (WHERE Cancelled IN (0, 1))
                AS cancellation_rate_pct,
            100 * AVG(Diverted) FILTER (WHERE Diverted IN (0, 1))
                AS diversion_rate_pct
        FROM {source}
        WHERE Origin IS NOT NULL
        GROUP BY 1
        ORDER BY flight_count DESC
        """
    ).df()
    save_table(airport, "origin_airport_performance", table_dir)

    dep_block = con.execute(
        f"""
        SELECT
            DepTimeBlk,
            COUNT(*) AS flight_count,
            100 * AVG(ArrDel15) FILTER (WHERE {ARRIVAL_ELIGIBLE})
                AS arr_delay_15_rate_pct,
            100 * AVG(Cancelled) FILTER (WHERE Cancelled IN (0, 1))
                AS cancellation_rate_pct
        FROM {source}
        WHERE DepTimeBlk IS NOT NULL
        GROUP BY 1
        ORDER BY DepTimeBlk
        """
    ).df()
    save_table(dep_block, "departure_time_block_performance", table_dir)

    day_names = "CASE DayOfWeek " + " ".join(
        f"WHEN {number} THEN '{name}'"
        for number, name in enumerate(
            ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
            start=1,
        )
    ) + " END"
    weekday = con.execute(
        f"""
        SELECT
            DayOfWeek,
            {day_names} AS day_name,
            COUNT(*) AS flight_count,
            100 * AVG(ArrDel15) FILTER (WHERE {ARRIVAL_ELIGIBLE})
                AS arr_delay_15_rate_pct,
            100 * AVG(Cancelled) FILTER (WHERE Cancelled IN (0, 1))
                AS cancellation_rate_pct
        FROM {source}
        WHERE DayOfWeek BETWEEN 1 AND 7
        GROUP BY 1, 2
        ORDER BY 1
        """
    ).df()
    save_table(weekday, "weekday_performance", table_dir)

    route = con.execute(
        f"""
        SELECT
            Origin,
            Dest,
            Origin || '→' || Dest AS route,
            COUNT(*) AS flight_count,
            100 * AVG(ArrDel15) FILTER (WHERE {ARRIVAL_ELIGIBLE})
                AS arr_delay_15_rate_pct,
            100 * AVG(Cancelled) FILTER (WHERE Cancelled IN (0, 1))
                AS cancellation_rate_pct,
            100 * AVG(Diverted) FILTER (WHERE Diverted IN (0, 1))
                AS diversion_rate_pct
        FROM {source}
        WHERE Origin IS NOT NULL AND Dest IS NOT NULL
        GROUP BY 1, 2, 3
        HAVING COUNT(*) >= 5000
        ORDER BY flight_count DESC
        """
    ).df()
    save_table(route, "routes_min_5000_flights", table_dir)

    heatmap = con.execute(
        f"""
        SELECT
            STRFTIME(FlightDate, '%Y-%m') AS month,
            DepTimeBlk,
            COUNT(*) FILTER (WHERE {ARRIVAL_ELIGIBLE}) AS eligible_flights,
            100 * AVG(ArrDel15) FILTER (WHERE {ARRIVAL_ELIGIBLE})
                AS arr_delay_15_rate_pct
        FROM {source}
        WHERE DepTimeBlk IS NOT NULL
        GROUP BY 1, 2
        ORDER BY 1, 2
        """
    ).df()
    save_table(heatmap, "month_by_departure_block", table_dir)

    cause_parts = []
    for column in CAUSE_COLUMNS:
        cause_parts.append(
            f"""
            SELECT
                '{CAUSE_LABELS[column]}' AS cause,
                COUNT({column}) AS observed_flights,
                COUNT(*) FILTER (WHERE {column} > 0) AS positive_flights,
                SUM({column}) AS reported_minutes
            FROM {source}
            WHERE Cancelled = 0 AND Diverted = 0 AND ArrDel15 = 1
            """
        )
    cause = con.execute(" UNION ALL ".join(cause_parts)).df()
    cause["share_of_reported_cause_minutes_pct"] = (
        100 * cause["reported_minutes"] / cause["reported_minutes"].sum()
    )
    cause = cause.sort_values("share_of_reported_cause_minutes_pct", ascending=False)
    save_table(cause, "reported_delay_causes", table_dir)

    cancellation_reason = con.execute(
        f"""
        SELECT
            COALESCE(CancellationCode, 'Missing') AS cancellation_code,
            CASE COALESCE(CancellationCode, 'Missing')
                WHEN 'A' THEN 'Carrier'
                WHEN 'B' THEN 'Weather'
                WHEN 'C' THEN 'National airspace'
                WHEN 'D' THEN 'Security'
                ELSE 'Missing reason'
            END AS reason,
            COUNT(*) AS cancelled_flights,
            100 * COUNT(*) / SUM(COUNT(*)) OVER () AS share_of_cancellations_pct
        FROM {source}
        WHERE Cancelled = 1
        GROUP BY 1, 2
        ORDER BY cancelled_flights DESC
        """
    ).df()
    save_table(cancellation_reason, "cancellation_reasons", table_dir)

    severity = con.execute(
        f"""
        SELECT
            QUANTILE_CONT(ArrDelayMinutes, 0.50) FILTER (
                WHERE {ARRIVAL_ELIGIBLE} AND ArrDelayMinutes >= 15
            ) AS p50_delayed_minutes,
            QUANTILE_CONT(ArrDelayMinutes, 0.75) FILTER (
                WHERE {ARRIVAL_ELIGIBLE} AND ArrDelayMinutes >= 15
            ) AS p75_delayed_minutes,
            QUANTILE_CONT(ArrDelayMinutes, 0.90) FILTER (
                WHERE {ARRIVAL_ELIGIBLE} AND ArrDelayMinutes >= 15
            ) AS p90_delayed_minutes,
            QUANTILE_CONT(ArrDelayMinutes, 0.95) FILTER (
                WHERE {ARRIVAL_ELIGIBLE} AND ArrDelayMinutes >= 15
            ) AS p95_delayed_minutes,
            QUANTILE_CONT(ArrDelayMinutes, 0.99) FILTER (
                WHERE {ARRIVAL_ELIGIBLE} AND ArrDelayMinutes >= 15
            ) AS p99_delayed_minutes
        FROM {source}
        """
    ).df().iloc[0]
    save_table(severity.to_frame().T, "arrival_delay_severity", table_dir)

    quality_checks = con.execute(
        f"""
        SELECT
            COUNT(*) FILTER (WHERE Cancelled NOT IN (0, 1) OR Cancelled IS NULL)
                AS invalid_cancelled,
            COUNT(*) FILTER (WHERE Diverted NOT IN (0, 1) OR Diverted IS NULL)
                AS invalid_diverted,
            COUNT(*) FILTER (
                WHERE ArrDel15 NOT IN (0, 1) AND ArrDel15 IS NOT NULL
            ) AS invalid_arrdel15,
            COUNT(*) FILTER (
                WHERE ArrDelayMinutes IS NOT NULL
                  AND ArrDelayGE15 IS DISTINCT FROM (ArrDelayMinutes >= 15)
            ) AS inconsistent_ge15,
            COUNT(*) FILTER (
                WHERE ArrDelayMinutes IS NOT NULL
                  AND ArrDelayGE30 IS DISTINCT FROM (ArrDelayMinutes >= 30)
            ) AS inconsistent_ge30,
            COUNT(*) FILTER (
                WHERE ArrDelayMinutes IS NOT NULL
                  AND ArrDelayGE45 IS DISTINCT FROM (ArrDelayMinutes >= 45)
            ) AS inconsistent_ge45
        FROM {source}
        """
    ).df()
    save_table(quality_checks, "quality_checks", table_dir)

    sns.set_theme(style="whitegrid", context="notebook")
    palette = sns.color_palette("colorblind")

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), sharex=True)
    x = range(len(monthly))
    ax1.bar(x, monthly["flight_count"] / 1000, color=palette[0], alpha=0.8)
    ax1.set_ylabel("Flights (thousands)")
    ax1.set_title("Monthly flight volume")
    ax2.plot(x, monthly["arr_delay_15_rate_pct"], marker="o", label="Arrival delay ≥15 min")
    ax2.plot(x, monthly["cancellation_rate_pct"], marker="o", label="Cancellation")
    ax2.set_ylabel("Rate (%)")
    ax2.set_title("Monthly outcome rates")
    ax2.legend(frameon=False, ncol=2)
    ax2.set_xticks(list(x), monthly["month"], rotation=45, ha="right")
    fig.tight_layout()
    fig.savefig(figure_dir / "01_monthly_trends.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    airline_plot = airline.sort_values("arr_delay_15_rate_pct")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 7), sharey=True)
    ax1.barh(airline_plot["Reporting_Airline"], airline_plot["arr_delay_15_rate_pct"], color=palette[0])
    ax1.set_xlabel("Arrival delay ≥15 min (%)")
    ax1.set_ylabel("Reporting airline")
    ax1.set_title("Arrival-delay rate")
    ax2.barh(airline_plot["Reporting_Airline"], airline_plot["cancellation_rate_pct"], color=palette[1])
    ax2.set_xlabel("Cancellation rate (%)")
    ax2.set_title("Cancellation rate")
    for idx, row in enumerate(airline_plot.itertuples(index=False)):
        ax1.text(row.arr_delay_15_rate_pct + 0.2, idx, f"n={row.flight_count/1e6:.2f}M", va="center", fontsize=8)
    fig.suptitle("Airline performance (unadjusted historical rates)")
    fig.tight_layout()
    fig.savefig(figure_dir / "02_airline_comparison.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    top_airports = airport.nlargest(20, "flight_count").sort_values("arr_delay_15_rate_pct")
    fig, ax = plt.subplots(figsize=(10, 8))
    ax.barh(top_airports["Origin"], top_airports["arr_delay_15_rate_pct"], color=palette[2])
    ax.set_xlabel("Arrival delay ≥15 min (%)")
    ax.set_ylabel("Origin airport")
    ax.set_title("Arrival-delay rate at the 20 busiest origin airports")
    for idx, row in enumerate(top_airports.itertuples(index=False)):
        ax.text(row.arr_delay_15_rate_pct + 0.15, idx, f"n={row.flight_count/1000:.0f}k", va="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(figure_dir / "03_origin_airport_comparison.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    heatmap_matrix = heatmap.pivot(index="DepTimeBlk", columns="month", values="arr_delay_15_rate_pct")
    heatmap_matrix = heatmap_matrix.reindex(sorted(heatmap_matrix.index))
    fig, ax = plt.subplots(figsize=(15, 8))
    sns.heatmap(heatmap_matrix, cmap="YlOrRd", annot=True, fmt=".0f", linewidths=0.3, cbar_kws={"label": "Arrival delay ≥15 min (%)"}, ax=ax)
    ax.set_xlabel("Month")
    ax.set_ylabel("Scheduled departure block (local time)")
    ax.set_title("Arrival-delay risk by month and scheduled departure time")
    fig.tight_layout()
    fig.savefig(figure_dir / "04_schedule_heatmap.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    cause_plot = cause.sort_values("share_of_reported_cause_minutes_pct")
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(cause_plot["cause"], cause_plot["share_of_reported_cause_minutes_pct"], color=palette[3])
    ax.set_xlabel("Share of reported cause minutes (%)")
    ax.set_ylabel("")
    ax.set_title("Composition of reported delay-cause minutes")
    fig.tight_layout()
    fig.savefig(figure_dir / "05_reported_delay_causes.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    cancel_plot = cancellation_reason.sort_values("share_of_cancellations_pct")
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(cancel_plot["reason"], cancel_plot["share_of_cancellations_pct"], color=palette[4])
    ax.set_xlabel("Share of cancellations (%)")
    ax.set_ylabel("")
    ax.set_title("Reported cancellation reasons")
    fig.tight_layout()
    fig.savefig(figure_dir / "06_cancellation_reasons.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    build_report(
        output_dir / "preliminary_eda.md",
        overview,
        airline,
        airport,
        monthly,
        dep_block,
        cause,
        cancellation_reason,
        severity,
    )

    print(f"EDA complete: {output_dir}")
    print(f"Rows analyzed: {row_count:,}")


if __name__ == "__main__":
    main()
