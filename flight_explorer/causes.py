"""Historical reported delay minutes, never inputs to the prediction model.

Enrich an existing bundle without refitting: python -m flight_explorer.causes
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

KEYS = ["Origin", "Dest", "Reporting_Airline", "DepTimeBlk"]
CAUSE_LABELS = {
    "CarrierDelay": "Airline operations",
    "WeatherDelay": "Extreme weather",
    "NASDelay": "National aviation system",
    "SecurityDelay": "Security",
    "LateAircraftDelay": "Late-arriving aircraft",
}
CAUSE_COLUMNS = list(CAUSE_LABELS)
MIN_CAUSE_SAMPLES = 30
SUMMARY_COLUMNS = ["historical_cause", "cause_share", "cause_samples"]


def cause_totals(frame):
    """Count complete, nonnegative cause reports on delayed, completed flights."""
    if not set(CAUSE_COLUMNS).issubset(frame.columns):
        return pd.DataFrame(columns=KEYS + CAUSE_COLUMNS + ["cause_samples"])
    values = frame[CAUSE_COLUMNS].apply(pd.to_numeric, errors="coerce")
    valid = (
        frame["Cancelled"].eq(0) & frame["Diverted"].eq(0)
        & frame["ArrDelayGE15"].eq(1)
        & values.notna().all(axis=1) & values.ge(0).all(axis=1)
        & np.isfinite(values).all(axis=1) & values.sum(axis=1).gt(0)
    )
    rows = frame.loc[valid, KEYS].join(values.loc[valid])
    rows["cause_samples"] = 1
    return rows.groupby(KEYS, observed=True)[CAUSE_COLUMNS + ["cause_samples"]].sum().reset_index()


def summarize_causes(totals, min_samples=MIN_CAUSE_SAMPLES):
    out = totals[KEYS].copy()
    out["cause_samples"] = totals["cause_samples"].astype(int)
    total_minutes = totals[CAUSE_COLUMNS].sum(axis=1)
    largest = totals[CAUSE_COLUMNS].max(axis=1)
    out["historical_cause"] = "Insufficient cause data"
    out["cause_share"] = np.nan
    sufficient = out["cause_samples"].ge(min_samples) & total_minutes.gt(0)
    for index in out.index[sufficient]:
        tied = totals.loc[index, CAUSE_COLUMNS].eq(largest.loc[index])
        labels = [CAUSE_LABELS[column] for column in tied.index[tied]]
        out.loc[index, "historical_cause"] = " / ".join(labels) + (" (tie)" if len(labels) > 1 else "")
        out.loc[index, "cause_share"] = largest.loc[index] / total_minutes.loc[index]
    return out[KEYS + SUMMARY_COLUMNS]


def main():
    import joblib
    import pyarrow.parquet as pq
    from .model import DEFAULT_ARTIFACT, load_artifact

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("full_data_25q1_26q2.parquet"))
    parser.add_argument("--artifact", type=Path, default=DEFAULT_ARTIFACT)
    args = parser.parse_args()
    bundle = load_artifact(args.artifact)
    start = pd.Timestamp(bundle["metadata"]["history_start"])
    stop = pd.Timestamp(bundle["metadata"]["history_end"]) + pd.Timedelta(days=1)
    origins = bundle["lookup"]["Origin"].unique()
    totals = []
    columns = KEYS + CAUSE_COLUMNS + ["FlightDate", "Cancelled", "Diverted", "ArrDelayGE15"]
    for batch in pq.ParquetFile(args.data).iter_batches(batch_size=250_000, columns=columns):
        frame = batch.to_pandas()
        dates = pd.to_datetime(frame["FlightDate"])
        frame = frame.loc[dates.ge(start) & dates.lt(stop) & frame["Origin"].isin(origins)]
        part = cause_totals(frame)
        if not part.empty:
            totals.append(part)
    if not totals:
        raise ValueError("No valid historical cause reports found; existing bundle was not changed.")
    combined = pd.concat(totals, ignore_index=True).groupby(KEYS, observed=True)[CAUSE_COLUMNS + ["cause_samples"]].sum().reset_index()
    summary = summarize_causes(combined)
    lookup = bundle["lookup"].drop(columns=SUMMARY_COLUMNS, errors="ignore")
    bundle["lookup"] = lookup.merge(summary, on=KEYS, how="left", validate="one_to_one")
    bundle["lookup"]["historical_cause"] = bundle["lookup"]["historical_cause"].fillna("Insufficient cause data")
    bundle["lookup"]["cause_samples"] = bundle["lookup"]["cause_samples"].fillna(0).astype(int)
    bundle["metadata"]["cause_min_samples"] = MIN_CAUSE_SAMPLES
    temporary = args.artifact.with_suffix(".tmp")
    joblib.dump(bundle, temporary, compress=3)
    temporary.replace(args.artifact)
    print(f"Added historical causes to {len(lookup):,} options; fitted model unchanged.")


if __name__ == "__main__":
    main()
