"""
Logistic regression: association between flight characteristics and
arrival delay >= 15 minutes (ArrDelayGE15).

Usage (midterm, small subset):
    python logistic_model.py --data full_data_25q1_26q2.parquet

Only information known at booking time is used as a feature (no leakage).
"""
import argparse
import os

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, roc_auc_score

TARGET = "ArrDelayGE15"
FEATURE_COLS = ["Reporting_Airline", "Origin", "Month", "DayOfWeek", "DepTimeBlk"]
# Columns that are NOT known at booking time. Must never be used as features.
LEAKY_COLS = [
    "DepDelay", "DepDelayMinutes", "DepDel15", "ArrDelay", "ArrDelayMinutes",
    "ArrTime", "DepTime", "ActualElapsedTime", "AirTime", "TaxiOut", "TaxiIn",
    "WheelsOff", "WheelsOn", "CarrierDelay", "WeatherDelay", "NASDelay",
    "SecurityDelay", "LateAircraftDelay", "ArrDelayGE15", "ArrDelayGE30",
    "ArrDelayGE45",
]
NEEDED_COLS = FEATURE_COLS + ["Distance", "FlightDate", "Cancelled", "Diverted",
                              "ArrDelayGE15"]
RARE_ORIGIN_MIN_COUNT = 1000   # origins with fewer flights become "Other"
SEED = 42


def prediction_features(frame):
    """Date-derived booking features used by the saved prediction pipeline."""
    categorical = [c for c in FEATURE_COLS if c not in {"Month", "DayOfWeek"}]
    out = frame[categorical].astype(str).copy()
    dates = pd.to_datetime(frame["FlightDate"], errors="raise")
    out["Month"] = dates.dt.month.astype(str)
    out["DayOfWeek"] = (dates.dt.dayofweek + 1).astype(str)
    out["LogDist"] = np.log1p(frame["Distance"].astype(float))
    return out


def build_prediction_pipeline():
    """The fitted booking-time model shared by analysis and the Streamlit app.

    Keeps this analysis's feature specification. Destination is used to look up
    route options and distance, but is not an independent model feature.
    """
    from sklearn.compose import ColumnTransformer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler
    return Pipeline([
        ("booking_features", FunctionTransformer(prediction_features)),
        ("encoding", ColumnTransformer([
            ("categorical", OneHotEncoder(handle_unknown="ignore", drop="first"), FEATURE_COLS),
            ("distance", StandardScaler(), ["LogDist"]),
        ])),
        ("model", LogisticRegression(C=1e6, max_iter=1000, random_state=SEED)),
    ])


def prepare(df, min_origin_count=RARE_ORIGIN_MIN_COUNT):
    """Filter to modelable flights and merge rare origins into 'Other'.
    Does not modify the input DataFrame."""
    out = df[(df["Cancelled"] == 0) & (df["Diverted"] == 0)]
    out = out.dropna(subset=[TARGET]).copy()
    out["Origin"] = merge_rare(out["Origin"], min_origin_count)
    out["LogDist"] = np.log1p(out["Distance"])
    return out


def merge_rare(series, min_count):
    """Replace categories appearing fewer than min_count times with 'Other'."""
    counts = series.value_counts()
    keep = counts[counts >= min_count].index
    return series.where(series.isin(keep), "Other")


def top_origins_subset(df, n=10):
    """Midterm scope reduction: keep only flights departing from the n busiest origins."""
    top = df["Origin"].value_counts().head(n).index
    return df[df["Origin"].isin(top)]


def build_X(df, columns=None):
    """One-hot encode features. If `columns` is given (from the training set),
    the output is aligned to exactly those columns."""
    # On inference, create every present indicator before aligning to training.
    # Dropping the inference batch's first category can erase a non-reference
    # training category (including every category in a one-row app request).
    X = pd.get_dummies(df[FEATURE_COLS].astype(str), drop_first=columns is None, dtype=float)
    X["LogDist"] = df["LogDist"].astype(float)
    if columns is not None:
        X = X.reindex(columns=columns, fill_value=0.0)
    return X


def time_split(df, cutoff):
    """Train: FlightDate <= cutoff. Test: FlightDate > cutoff."""
    d = pd.to_datetime(df["FlightDate"])
    cutoff = pd.Timestamp(cutoff)
    return df[d <= cutoff], df[d > cutoff]


def odds_ratio_table(X, y, max_rows=200_000, seed=SEED):
    """Odds ratios with 95% CI. Uses statsmodels if installed (on a sample if
    large); otherwise falls back to sklearn coefficients without CI."""
    try:
        import statsmodels.api as sm
        if len(X) > max_rows:
            idx = X.sample(max_rows, random_state=seed).index
            Xs, ys = X.loc[idx], y.loc[idx]
        else:
            Xs, ys = X, y
        res = sm.Logit(ys.astype(float), sm.add_constant(Xs)).fit(disp=0)
        ci = res.conf_int()
        tab = pd.DataFrame({
            "variable": res.params.index,
            "odds_ratio": np.exp(res.params.values),
            "ci_low": np.exp(ci[0].values),
            "ci_high": np.exp(ci[1].values),
        })
        return tab[tab["variable"] != "const"].reset_index(drop=True)
    except ImportError:
        m = LogisticRegression(C=1e6, max_iter=1000, random_state=SEED).fit(X, y)
        return pd.DataFrame({"variable": X.columns,
                             "odds_ratio": np.exp(m.coef_[0]),
                             "ci_low": np.nan, "ci_high": np.nan})


def fit_and_evaluate(df, cutoff, min_origin_count=RARE_ORIGIN_MIN_COUNT):
    """Split first; learn origin grouping and encoding from training only."""
    raw_train, raw_test = time_split(df, cutoff)
    keep_origins = raw_train["Origin"].value_counts()
    keep_origins = keep_origins[keep_origins >= min_origin_count].index
    train = prepare(raw_train, min_origin_count=1)
    test = prepare(raw_test, min_origin_count=1)
    train["Origin"] = train["Origin"].where(train["Origin"].isin(keep_origins), "Other")
    test["Origin"] = test["Origin"].where(test["Origin"].isin(keep_origins), "Other")
    # Use the same date-derived features for inference and odds-ratio analysis.
    for part in (train, test):
        dates = pd.to_datetime(part["FlightDate"])
        part["Month"] = dates.dt.month
        part["DayOfWeek"] = dates.dt.dayofweek + 1
    X_train = build_X(train)
    y_train, y_test = train[TARGET].astype(int), test[TARGET].astype(int)

    pipeline = build_prediction_pipeline()
    pipeline.fit(train, y_train)
    p = pipeline.predict_proba(test)[:, 1]
    base = np.full(len(y_test), y_train.mean())   # baseline: always predict train delay rate

    metrics = {
        "n_train": len(train), "n_test": len(test),
        "train_delay_rate": float(y_train.mean()),
        "test_delay_rate": float(y_test.mean()),
        "auc": float(roc_auc_score(y_test, p)),
        "log_loss_model": float(log_loss(y_test, p)),
        "log_loss_baseline": float(log_loss(y_test, base)),
    }
    table = odds_ratio_table(X_train, y_train.set_axis(X_train.index))
    return metrics, table


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="path to the parquet file")
    ap.add_argument("--top-origins", type=int, default=10)
    ap.add_argument("--start", default="2025-01-01")
    ap.add_argument("--end", default="2025-03-31")
    ap.add_argument("--cutoff", default="2025-02-28", help="last training date")
    ap.add_argument("--out", default="reports/logistic")
    a = ap.parse_args()

    df = pd.read_parquet(a.data, columns=NEEDED_COLS)
    d = pd.to_datetime(df["FlightDate"])
    df = df[(d >= a.start) & (d <= a.end)]
    # Scope is selected using history only, before looking at the holdout.
    historical, _ = time_split(df, a.cutoff)
    origins = historical["Origin"].value_counts().head(a.top_origins).index
    df = df[df["Origin"].isin(origins)]
    print(f"Subset rows: {len(df):,}")

    metrics, table = fit_and_evaluate(df, a.cutoff, min_origin_count=1)
    os.makedirs(a.out, exist_ok=True)
    table.sort_values("odds_ratio", ascending=False).to_csv(
        f"{a.out}/odds_ratios.csv", index=False)
    pd.Series(metrics).to_csv(f"{a.out}/metrics.csv", header=["value"])
    print(pd.Series(metrics))
    print(table.sort_values("odds_ratio", ascending=False).head(15))


if __name__ == "__main__":
    main()
