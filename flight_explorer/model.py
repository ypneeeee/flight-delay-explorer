"""Shared training and inference contract. Load only artifacts you trust."""
from pathlib import Path

import joblib
import pandas as pd
from regression.logistic_model import build_prediction_pipeline

from .features import KEYS

DEFAULT_ARTIFACT = Path(__file__).resolve().parents[1] / "artifacts" / "flight_model.joblib"


def new_pipeline():
    return build_prediction_pipeline()


def load_artifact(path=DEFAULT_ARTIFACT):
    artifact = joblib.load(path)
    if artifact.get("schema_version") != 1:
        raise ValueError("Unsupported model artifact. Rebuild it with flight_explorer.train.")
    return artifact


def rank_options(artifact, origin, destination, travel_date, window="Any time", min_samples=None):
    """Rank observed options only; never infer actual schedule availability."""
    date = pd.Timestamp(travel_date)
    if pd.isna(date):
        raise ValueError("Choose a valid travel date.")
    if date.month not in artifact["metadata"]["months"]:
        raise ValueError("Insufficient seasonal data for this month. Choose another month.")
    options = artifact["lookup"]
    options = options[options["Origin"].eq(origin) & options["Dest"].eq(destination)]
    if window != "Any time":
        options = options[options["DepTimeBlk"].eq(window)]
    threshold = artifact["metadata"]["min_samples"] if min_samples is None else min_samples
    options = options[options["completed_samples"].ge(threshold)].copy()
    # Sampling during training may leave rare categories unrepresented.
    encoder = artifact["pipeline"].named_steps["encoding"].named_transformers_["categorical"]
    for column, known in zip(encoder.feature_names_in_, encoder.categories_):
        if column in KEYS:
            options = options[options[column].astype(str).isin(known)]
    if options.empty:
        return options.assign(delay_probability=pd.Series(dtype=float))
    options["FlightDate"] = date
    options["delay_probability"] = artifact["pipeline"].predict_proba(options)[:, 1]
    return options.sort_values(
        ["delay_probability", "Reporting_Airline", "DepTimeBlk"], kind="stable"
    ).reset_index(drop=True)
