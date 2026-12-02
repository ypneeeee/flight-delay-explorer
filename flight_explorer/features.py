"""Booking features and historical counts, independent of the model runtime."""
import numpy as np
import pandas as pd
from .flight_codes import NUMBER_COLUMN, summarize_flight_codes, attach_codes
from .causes import CAUSE_COLUMNS, cause_totals, summarize_causes

KEYS = ["Origin", "Dest", "Reporting_Airline", "DepTimeBlk"]
CATEGORIES = KEYS + ["Month", "DayOfWeek"]
COLUMNS = KEYS + ["FlightDate", "Distance", "Cancelled", "Diverted", "ArrDelayGE15"] + CAUSE_COLUMNS + [NUMBER_COLUMN]


def booking_features(frame):
    """BTS weekdays are Monday=1 through Sunday=7; times are origin-local."""
    out = frame[KEYS].astype(str).copy()
    dates = pd.to_datetime(frame["FlightDate"], errors="raise")
    out["Month"] = dates.dt.month.astype(str)
    out["DayOfWeek"] = (dates.dt.dayofweek + 1).astype(str)
    out["LogDist"] = np.log1p(frame["Distance"].astype(float))
    return out


def modelable(frame):
    return (
        frame["Cancelled"].eq(0) & frame["Diverted"].eq(0)
        & frame["ArrDelayGE15"].isin([0, 1])
        & frame["Distance"].notna() & frame["Distance"].ge(0)
        & np.isfinite(frame["Distance"])
        & frame[KEYS + ["FlightDate"]].notna().all(axis=1)
    )


def build_lookup(history):
    """All scheduled flights count toward cancellation denominators."""
    work = history.copy()
    work["completed_samples"] = modelable(work).astype(int)
    work["cancelled_flights"] = work["Cancelled"].eq(1).astype(int)
    # Distances are taken from completed flights with usable model features.
    work["Distance"] = work["Distance"].where(modelable(work))
    lookup = work.groupby(KEYS, observed=True).agg(
        historical_flights=("Cancelled", "size"),
        completed_samples=("completed_samples", "sum"),
        cancelled_flights=("cancelled_flights", "sum"),
        Distance=("Distance", "median"),
    ).reset_index()
    lookup["cancellation_rate"] = lookup["cancelled_flights"] / lookup["historical_flights"]
    summary = summarize_causes(cause_totals(history))
    lookup = lookup.merge(summary, on=KEYS, how="left", validate="one_to_one")
    lookup["historical_cause"] = lookup["historical_cause"].fillna("Insufficient cause data")
    lookup["cause_samples"] = lookup["cause_samples"].fillna(0).astype(int)
    return attach_codes(lookup, summarize_flight_codes(history))
