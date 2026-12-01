"""Export a single preprocessing/model/lookup bundle: python -m flight_explorer.train."""
import argparse
import json
import warnings
from pathlib import Path

import joblib
import pandas as pd
import sklearn
from sklearn.exceptions import ConvergenceWarning
from sklearn.metrics import log_loss, roc_auc_score

from .features import COLUMNS, build_lookup, modelable
from .model import DEFAULT_ARTIFACT, new_pipeline
from .causes import MIN_CAUSE_SAMPLES


def train_artifact(frame, cutoff, max_train_rows=300_000, min_samples=30):
    if min_samples < 1 or max_train_rows < 2:
        raise ValueError("min_samples must be positive and max_train_rows must be at least 2.")
    dates = pd.to_datetime(frame["FlightDate"])
    cutoff_end = pd.Timestamp(cutoff).normalize() + pd.Timedelta(days=1)
    history = frame.loc[dates < cutoff_end].copy()
    train = history.loc[modelable(history)]
    test = frame.loc[(dates >= cutoff_end) & modelable(frame)]
    if train.empty or test.empty or train["ArrDelayGE15"].nunique() != 2:
        raise ValueError("Provide training flights with both outcomes and a nonempty later holdout.")
    training_pool = len(train)
    if len(train) > max_train_rows:
        train = train.sample(max_train_rows, random_state=42)
    if train["ArrDelayGE15"].nunique() != 2:
        raise ValueError("The training sample needs both outcomes. Increase --max-train-rows.")
    if len(test) > 100_000:
        test = test.sample(100_000, random_state=42)
    pipeline = new_pipeline()
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        pipeline.fit(train, train["ArrDelayGE15"].astype(int))
    probability = pipeline.predict_proba(test)[:, 1]
    y = test["ArrDelayGE15"].astype(int)
    baseline = float(train["ArrDelayGE15"].mean())
    metadata = {
        "model_source": "regression.logistic_model.build_prediction_pipeline",
        "cause_min_samples": MIN_CAUSE_SAMPLES,
        "history_start": str(pd.to_datetime(history["FlightDate"]).min().date()),
        "history_end": str(pd.to_datetime(history["FlightDate"]).max().date()),
        "cutoff": str(pd.Timestamp(cutoff).date()),
        "training_pool": training_pool, "training_rows": len(train),
        "evaluation_rows": len(test), "min_samples": min_samples,
        "months": sorted(pd.to_datetime(train["FlightDate"]).dt.month.unique().tolist()),
        "sklearn_version": sklearn.__version__,
        "holdout_auc": float(roc_auc_score(y, probability)) if y.nunique() == 2 else None,
        "holdout_log_loss": float(log_loss(y, probability, labels=[0, 1])),
        "baseline_log_loss": float(log_loss(y, [baseline] * len(y), labels=[0, 1])),
    }
    return {"schema_version": 1, "pipeline": pipeline,
            "lookup": build_lookup(history), "metadata": metadata}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default="full_data_25q1_26q2.parquet")
    parser.add_argument("--start", default="2025-01-01")
    parser.add_argument("--end", default="2026-06-30")
    parser.add_argument("--cutoff", default="2026-03-31")
    parser.add_argument("--top-origins", type=int, default=10, help="0 includes all origins")
    parser.add_argument("--max-train-rows", type=int, default=300_000)
    parser.add_argument("--min-samples", type=int, default=30)
    parser.add_argument("--out", type=Path, default=DEFAULT_ARTIFACT)
    args = parser.parse_args()
    frame = pd.read_parquet(args.data, columns=COLUMNS, filters=[
        ("FlightDate", ">=", pd.Timestamp(args.start)),
        ("FlightDate", "<", pd.Timestamp(args.end) + pd.Timedelta(days=1)),
    ])
    if args.top_origins < 0:
        parser.error("--top-origins must be nonnegative")
    if args.top_origins:
        # Select coverage from history, never from the held-out future.
        cutoff_end = pd.Timestamp(args.cutoff).normalize() + pd.Timedelta(days=1)
        history = frame.loc[pd.to_datetime(frame["FlightDate"]) < cutoff_end]
        origins = history["Origin"].value_counts().head(args.top_origins).index
        frame = frame.loc[frame["Origin"].isin(origins)].copy()
    artifact = train_artifact(frame, args.cutoff, args.max_train_rows, args.min_samples)
    artifact["metadata"]["source"] = Path(args.data).name
    args.out.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.out.with_suffix(".tmp")
    joblib.dump(artifact, temporary, compress=3)
    temporary.replace(args.out)
    print(json.dumps(artifact["metadata"], indent=2))
    print(f"Saved {args.out}")


if __name__ == "__main__":
    main()
