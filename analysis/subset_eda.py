"""Focused EDA by calendar quarter and selected airports (LAX/SAN by default)."""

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

ARRIVAL_ELIGIBLE = "Cancelled = 0 AND Diverted = 0 AND ArrDel15 IS NOT NULL"
CAUSES = {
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
    )
    parser.add_argument("--airports", nargs="+", default=["LAX", "SAN"])
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "reports" / "subset_eda",
    )
    parser.add_argument("--min-airline-flights", type=int, default=2_000)
    parser.add_argument("--min-time-block-flights", type=int, default=500)
    return parser.parse_args()


def sql_path(path: Path) -> str:
    return str(path.resolve()).replace("'", "''")


def normalize_airports(values: list[str]) -> list[str]:
    airports = []
    for value in values:
        airport = value.strip().upper()
        if len(airport) != 3 or not airport.isascii() or not airport.isalpha():
            raise ValueError(f"Invalid three-letter airport code: {value!r}")
        if airport not in airports:
            airports.append(airport)
    if len(airports) < 2:
        raise ValueError("Provide at least two airport codes for comparison")
    return airports


def save(frame: pd.DataFrame, name: str, directory: Path) -> pd.DataFrame:
    frame.to_csv(directory / f"{name}.csv", index=False)
    return frame


def percent(value: float) -> str:
    return f"{value:.1f}%"


def make_report(
    path: Path,
    airports: list[str],
    quarterly: pd.DataFrame,
    airport_summary: pd.DataFrame,
    routes: pd.DataFrame,
    causes: pd.DataFrame,
    min_airline_flights: int,
    min_time_block_flights: int,
) -> None:
    highest_quarter = quarterly.loc[quarterly["arr_delay_15_rate_pct"].idxmax()]
    lowest_quarter = quarterly.loc[quarterly["arr_delay_15_rate_pct"].idxmin()]
    origin_summary = airport_summary.query("perspective == 'Origin'")
    highest_origin = origin_summary.loc[origin_summary["arr_delay_15_rate_pct"].idxmax()]
    lowest_origin = origin_summary.loc[origin_summary["arr_delay_15_rate_pct"].idxmin()]

    airport_lines = "\n".join(
        f"- **{row.airport} as {row.perspective.lower()}:** "
        f"{int(row.flight_count):,} flights; "
        f"{percent(row.arr_delay_15_rate_pct)} delayed at least 15 minutes; "
        f"{percent(row.cancellation_rate_pct)} cancelled."
        for row in airport_summary.itertuples(index=False)
    )
    route_lines = "\n".join(
        f"- **{row.route}:** {int(row.flight_count):,} flights; "
        f"{percent(row.arr_delay_15_rate_pct)} arrival-delay rate; "
        f"{percent(row.cancellation_rate_pct)} cancellation rate."
        for row in routes.itertuples(index=False)
    ) or "- No direct routes were observed between the selected airports."
    leading_causes = (
        causes.sort_values(
            ["airport", "share_of_reported_minutes_pct"],
            ascending=[True, False],
        )
        .groupby("airport", as_index=False)
        .head(1)
    )
    cause_lines = "\n".join(
        f"- **{row.airport}:** {row.cause} contributed the largest share of "
        f"reported cause minutes ({percent(row.share_of_reported_minutes_pct)})."
        for row in leading_causes.itertuples(index=False)
    )
    airport_text = " and ".join(airports)

    report = f"""# Focused EDA: quarters and {airport_text}

## Scope and definitions

This analysis uses all records in the full dataset but reports two bounded
views: calendar year-quarter groups and flights associated with {airport_text}.
Each row remains one reported flight.

- Arrival-delay rates use noncancelled, nondiverted flights with observed
  `ArrDel15`; missing labels are not treated as on time.
- Cancellation and diversion rates use all records with valid flags.
- Origin and destination views are kept separate because they answer different
  questions.
- Airline comparisons require at least {min_airline_flights:,} flights for the
  airline at that origin airport.
- Scheduled departure-time rates require at least
  {min_time_block_flights:,} eligible flights in the airport-time block; smaller
  cells are displayed as unavailable.

## Quarter-level findings

- **{highest_quarter.period}** had the highest quarter-level arrival-delay rate
  at **{percent(highest_quarter.arr_delay_15_rate_pct)}**.
- **{lowest_quarter.period}** had the lowest at
  **{percent(lowest_quarter.arr_delay_15_rate_pct)}**.
- The data cover six consecutive quarters, but only 2025 contains all four
  quarters. Year-over-year conclusions should compare matching quarters.

## Selected-airport findings

{airport_lines}

Among the selected origins, **{highest_origin.airport}** had the higher
unadjusted arrival-delay rate ({percent(highest_origin.arr_delay_15_rate_pct)}),
while **{lowest_origin.airport}** had the lower rate
({percent(lowest_origin.arr_delay_15_rate_pct)}). This is not an isolated airport
effect because airline, route, and departure-time mixes differ.

## Direct routes

{route_lines}

## Reported causes among delayed regular flights

{cause_lines}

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
"""
    path.write_text(report, encoding="utf-8")


def main() -> None:
    args = parse_args()
    airports = normalize_airports(args.airports)
    if args.min_airline_flights < 1:
        raise ValueError("--min-airline-flights must be positive")
    if args.min_time_block_flights < 1:
        raise ValueError("--min-time-block-flights must be positive")

    data_path = args.data.resolve()
    if not data_path.is_file() or data_path.is_symlink():
        raise FileNotFoundError(f"Expected a regular local dataset: {data_path}")

    output = args.output.resolve()
    table_dir = output / "tables"
    figure_dir = output / "figures"
    table_dir.mkdir(parents=True, exist_ok=True)
    figure_dir.mkdir(parents=True, exist_ok=True)
    (PROJECT_ROOT / ".tmp" / "matplotlib").mkdir(parents=True, exist_ok=True)

    airport_sql = ", ".join(f"'{code}'" for code in airports)
    con = duckdb.connect()
    source = f"read_parquet('{sql_path(data_path)}')"

    observed = {
        row[0]
        for row in con.execute(
            f"""SELECT airport FROM (
                SELECT DISTINCT Origin AS airport FROM {source}
                UNION SELECT DISTINCT Dest AS airport FROM {source}
            ) WHERE airport IN ({airport_sql})"""
        ).fetchall()
    }
    missing = sorted(set(airports) - observed)
    if missing:
        raise ValueError(f"Airport codes not found in the dataset: {missing}")

    quarterly = save(
        con.execute(
            f"""SELECT Year, Quarter,
                CAST(Year AS VARCHAR) || ' Q' || CAST(Quarter AS VARCHAR) AS period,
                COUNT(*) AS flight_count,
                COUNT(*) FILTER (WHERE {ARRIVAL_ELIGIBLE}) AS arrival_eligible_count,
                100 * AVG(ArrDel15) FILTER (WHERE {ARRIVAL_ELIGIBLE}) AS arr_delay_15_rate_pct,
                100 * AVG(CAST(ArrDelayGE30 AS INTEGER)) FILTER (
                    WHERE Cancelled=0 AND Diverted=0 AND ArrDelayGE30 IS NOT NULL
                ) AS arr_delay_30_rate_pct,
                100 * AVG(CAST(ArrDelayGE45 AS INTEGER)) FILTER (
                    WHERE Cancelled=0 AND Diverted=0 AND ArrDelayGE45 IS NOT NULL
                ) AS arr_delay_45_rate_pct,
                AVG(ArrDelayMinutes) FILTER (
                    WHERE Cancelled=0 AND Diverted=0 AND ArrDelayMinutes IS NOT NULL
                ) AS mean_arr_delay_minutes,
                100 * AVG(Cancelled) FILTER (WHERE Cancelled IN (0,1)) AS cancellation_rate_pct,
                100 * AVG(Diverted) FILTER (WHERE Diverted IN (0,1)) AS diversion_rate_pct
            FROM {source} GROUP BY 1,2,3 ORDER BY 1,2"""
        ).df(),
        "quarterly_performance",
        table_dir,
    )

    summary_query = f"""SELECT 'Origin' AS perspective, Origin AS airport,
            COUNT(*) AS flight_count,
            COUNT(*) FILTER (WHERE {ARRIVAL_ELIGIBLE}) AS arrival_eligible_count,
            100*AVG(ArrDel15) FILTER (WHERE {ARRIVAL_ELIGIBLE}) AS arr_delay_15_rate_pct,
            100*AVG(Cancelled) FILTER (WHERE Cancelled IN (0,1)) AS cancellation_rate_pct,
            100*AVG(Diverted) FILTER (WHERE Diverted IN (0,1)) AS diversion_rate_pct
        FROM {source} WHERE Origin IN ({airport_sql}) GROUP BY 1,2
        UNION ALL
        SELECT 'Destination', Dest, COUNT(*),
            COUNT(*) FILTER (WHERE {ARRIVAL_ELIGIBLE}),
            100*AVG(ArrDel15) FILTER (WHERE {ARRIVAL_ELIGIBLE}),
            100*AVG(Cancelled) FILTER (WHERE Cancelled IN (0,1)),
            100*AVG(Diverted) FILTER (WHERE Diverted IN (0,1))
        FROM {source} WHERE Dest IN ({airport_sql}) GROUP BY 1,2
        ORDER BY perspective, airport"""
    airport_summary = save(
        con.execute(summary_query).df(), "selected_airport_summary", table_dir
    )

    airport_quarterly = save(
        con.execute(
            f"""SELECT Origin AS airport, Year, Quarter,
                CAST(Year AS VARCHAR) || ' Q' || CAST(Quarter AS VARCHAR) AS period,
                COUNT(*) AS flight_count,
                COUNT(*) FILTER (WHERE {ARRIVAL_ELIGIBLE}) AS arrival_eligible_count,
                100*AVG(ArrDel15) FILTER (WHERE {ARRIVAL_ELIGIBLE}) AS arr_delay_15_rate_pct,
                100*AVG(Cancelled) FILTER (WHERE Cancelled IN (0,1)) AS cancellation_rate_pct,
                100*AVG(Diverted) FILTER (WHERE Diverted IN (0,1)) AS diversion_rate_pct
            FROM {source} WHERE Origin IN ({airport_sql})
            GROUP BY 1,2,3,4 ORDER BY 2,3,1"""
        ).df(),
        "selected_airport_quarterly",
        table_dir,
    )

    routes = save(
        con.execute(
            f"""SELECT Origin, Dest, Origin || '→' || Dest AS route,
                COUNT(*) AS flight_count,
                COUNT(*) FILTER (WHERE {ARRIVAL_ELIGIBLE}) AS arrival_eligible_count,
                100*AVG(ArrDel15) FILTER (WHERE {ARRIVAL_ELIGIBLE}) AS arr_delay_15_rate_pct,
                100*AVG(Cancelled) FILTER (WHERE Cancelled IN (0,1)) AS cancellation_rate_pct,
                100*AVG(Diverted) FILTER (WHERE Diverted IN (0,1)) AS diversion_rate_pct
            FROM {source} WHERE Origin IN ({airport_sql}) AND Dest IN ({airport_sql})
                AND Origin <> Dest GROUP BY 1,2,3 ORDER BY 1,2"""
        ).df(),
        "routes_between_selected_airports",
        table_dir,
    )

    airline_airport = save(
        con.execute(
            f"""SELECT Origin AS airport, Reporting_Airline,
                COUNT(*) AS flight_count,
                COUNT(*) FILTER (WHERE {ARRIVAL_ELIGIBLE}) AS arrival_eligible_count,
                100*AVG(ArrDel15) FILTER (WHERE {ARRIVAL_ELIGIBLE}) AS arr_delay_15_rate_pct,
                100*AVG(Cancelled) FILTER (WHERE Cancelled IN (0,1)) AS cancellation_rate_pct
            FROM {source} WHERE Origin IN ({airport_sql})
                AND Reporting_Airline IS NOT NULL GROUP BY 1,2
            HAVING COUNT(*) >= {args.min_airline_flights}
            ORDER BY 1, arr_delay_15_rate_pct DESC"""
        ).df(),
        "airline_performance_at_selected_origins",
        table_dir,
    )

    departure_block = save(
        con.execute(
            f"""SELECT Origin AS airport, DepTimeBlk, COUNT(*) AS flight_count,
                COUNT(*) FILTER (WHERE {ARRIVAL_ELIGIBLE}) AS arrival_eligible_count,
                100*AVG(ArrDel15) FILTER (WHERE {ARRIVAL_ELIGIBLE}) AS arr_delay_15_rate_pct,
                100*AVG(Cancelled) FILTER (WHERE Cancelled IN (0,1)) AS cancellation_rate_pct
            FROM {source} WHERE Origin IN ({airport_sql}) AND DepTimeBlk IS NOT NULL
            GROUP BY 1,2 ORDER BY 2,1"""
        ).df(),
        "departure_time_at_selected_origins",
        table_dir,
    )

    cause_queries = [
        f"""SELECT Origin AS airport, '{label}' AS cause,
            COUNT({column}) AS observed_flights,
            COUNT(*) FILTER (WHERE {column} > 0) AS positive_flights,
            SUM({column}) AS reported_minutes
        FROM {source} WHERE Origin IN ({airport_sql})
            AND Cancelled=0 AND Diverted=0 AND ArrDel15=1 GROUP BY 1,2"""
        for column, label in CAUSES.items()
    ]
    causes = con.execute(" UNION ALL ".join(cause_queries)).df()
    causes["share_of_reported_minutes_pct"] = causes.groupby("airport")[
        "reported_minutes"
    ].transform(lambda values: 100 * values / values.sum())
    causes = save(
        causes.sort_values(
            ["airport", "share_of_reported_minutes_pct"], ascending=[True, False]
        ),
        "reported_causes_at_selected_origins",
        table_dir,
    )

    cancellation_reasons = save(
        con.execute(
            f"""SELECT Origin AS airport, COALESCE(CancellationCode,'Missing') AS code,
                CASE COALESCE(CancellationCode,'Missing')
                    WHEN 'A' THEN 'Carrier' WHEN 'B' THEN 'Weather'
                    WHEN 'C' THEN 'National airspace' WHEN 'D' THEN 'Security'
                    ELSE 'Missing reason' END AS reason,
                COUNT(*) AS cancelled_flights,
                100*COUNT(*)/SUM(COUNT(*)) OVER (PARTITION BY Origin) AS share_pct
            FROM {source} WHERE Origin IN ({airport_sql}) AND Cancelled=1
            GROUP BY 1,2,3 ORDER BY 1, cancelled_flights DESC"""
        ).df(),
        "cancellation_reasons_at_selected_origins",
        table_dir,
    )
    del cancellation_reasons

    sns.set_theme(style="whitegrid", context="notebook")
    colors = sns.color_palette("colorblind", n_colors=max(6, len(airports)))

    positions = range(len(quarterly))
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(11, 8), sharex=True)
    top.bar(positions, quarterly["flight_count"] / 1_000_000, color=colors[0])
    top.set_ylabel("Flights (millions)")
    top.set_title("Flight volume by quarter")
    bottom.plot(positions, quarterly["arr_delay_15_rate_pct"], marker="o", label="Delay ≥15 min")
    bottom.plot(positions, quarterly["cancellation_rate_pct"], marker="o", label="Cancellation")
    bottom.plot(positions, quarterly["diversion_rate_pct"], marker="o", label="Diversion")
    bottom.set_ylabel("Rate (%)")
    bottom.set_xticks(list(positions), quarterly["period"])
    bottom.legend(frameon=False, ncol=3)
    bottom.set_title("Quarterly outcome rates")
    fig.tight_layout()
    fig.savefig(figure_dir / "01_quarterly_outcomes.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 5.5))
    sns.lineplot(data=airport_quarterly, x="period", y="arr_delay_15_rate_pct", hue="airport", marker="o", linewidth=2, ax=ax)
    ax.set(xlabel="Quarter", ylabel="Arrival delay ≥15 min (%)", title="Quarterly delay rate by origin airport")
    ax.legend(title="Origin", frameon=False)
    fig.tight_layout()
    fig.savefig(figure_dir / "02_airport_quarterly_delay.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    sns.barplot(data=airport_summary, x="airport", y="arr_delay_15_rate_pct", hue="perspective", ax=axes[0])
    axes[0].set(xlabel="Airport", ylabel="Arrival delay ≥15 min (%)", title="Arrival-delay rate")
    sns.barplot(data=airport_summary, x="airport", y="cancellation_rate_pct", hue="perspective", ax=axes[1])
    axes[1].set(xlabel="Airport", ylabel="Cancellation rate (%)", title="Cancellation rate")
    for axis in axes:
        axis.legend(title="Airport role", frameon=False)
    fig.suptitle("Selected-airport outcomes: origin and destination views")
    fig.tight_layout()
    fig.savefig(figure_dir / "03_airport_summary.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    fig, axes = plt.subplots(1, len(airports), figsize=(6 * len(airports), 6), squeeze=False)
    for index, airport in enumerate(airports):
        subset = airline_airport.query("airport == @airport").sort_values("arr_delay_15_rate_pct")
        axes[0, index].barh(subset["Reporting_Airline"], subset["arr_delay_15_rate_pct"], color=colors[index])
        axes[0, index].set(xlabel="Arrival delay ≥15 min (%)", ylabel="Reporting airline", title=f"{airport}: ≥{args.min_airline_flights:,} flights")
        for row_number, row in enumerate(subset.itertuples(index=False)):
            axes[0, index].text(row.arr_delay_15_rate_pct + 0.15, row_number, f"n={row.flight_count/1000:.0f}k", va="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(figure_dir / "04_airline_by_airport.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    stable_blocks = departure_block.assign(
        stable_rate=departure_block["arr_delay_15_rate_pct"].where(
            departure_block["arrival_eligible_count"] >= args.min_time_block_flights
        )
    )
    time_matrix = stable_blocks.pivot(index="DepTimeBlk", columns="airport", values="stable_rate").reindex(columns=airports)
    fig, ax = plt.subplots(figsize=(7, 9))
    sns.heatmap(time_matrix, annot=True, fmt=".1f", cmap="YlOrRd", linewidths=0.4, cbar_kws={"label": "Arrival delay ≥15 min (%)"}, ax=ax)
    ax.set(xlabel="Origin airport", ylabel="Scheduled departure block (local time)", title="Delay risk by scheduled departure time")
    fig.tight_layout()
    fig.savefig(figure_dir / "05_departure_time_by_airport.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    cause_matrix = causes.pivot(index="airport", columns="cause", values="share_of_reported_minutes_pct").reindex(index=airports).fillna(0)
    fig, ax = plt.subplots(figsize=(10, 5.5))
    cause_matrix.plot(kind="bar", stacked=True, color=sns.color_palette("colorblind", n_colors=len(cause_matrix.columns)), ax=ax)
    ax.set(xlabel="Origin airport", ylabel="Share of reported cause minutes (%)", title="Reported delay-cause composition")
    ax.tick_params(axis="x", rotation=0)
    ax.legend(title="Cause", frameon=False, bbox_to_anchor=(1.02, 1), loc="upper left")
    fig.tight_layout()
    fig.savefig(figure_dir / "06_delay_causes_by_airport.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    make_report(
        output / "subset_eda.md",
        airports,
        quarterly,
        airport_summary,
        routes,
        causes,
        args.min_airline_flights,
        args.min_time_block_flights,
    )
    print(f"Focused EDA complete: {output}")
    print(f"Airports: {', '.join(airports)}; quarters: {len(quarterly)}")


if __name__ == "__main__":
    main()
