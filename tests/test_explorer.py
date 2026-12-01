"""Run: python -m unittest discover -s tests -v."""
import tempfile
import unittest
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from flight_explorer.model import load_artifact, rank_options
from regression.logistic_model import prediction_features as booking_features
from flight_explorer.train import train_artifact


def flights():
    rng = np.random.default_rng(42)
    n = 800
    return pd.DataFrame({
        "FlightDate": pd.date_range("2025-01-01", periods=n, freq="6h"),
        "Origin": "LAX", "Dest": "JFK",
        "Reporting_Airline": np.where(np.arange(n) % 2, "AA", "DL"),
        "DepTimeBlk": np.where(np.arange(n) % 4 < 2, "0600-0659", "1800-1859"),
        "Distance": 2475.0, "Cancelled": (np.arange(n) % 23 == 0).astype(int),
        "Diverted": (np.arange(n) % 29 == 0).astype(int),
        "ArrDelayGE15": (rng.random(n) < np.where(np.arange(n) % 2, .4, .15)).astype(int),
    })


class ExplorerIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frame = flights()
        cls.artifact = train_artifact(cls.frame, "2025-05-31", min_samples=10)

    def test_export_and_app_scoring_match_training(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model.joblib"
            joblib.dump(self.artifact, path)
            loaded = load_artifact(path)
            options = loaded["lookup"].copy()
            options["FlightDate"] = pd.Timestamp("2026-01-05")
            options["delay_probability"] = self.artifact["pipeline"].predict_proba(options)[:, 1]
            expected = options.sort_values(
                ["delay_probability", "Reporting_Airline", "DepTimeBlk"], kind="stable"
            ).reset_index(drop=True)
            actual = rank_options(loaded, "LAX", "JFK", "2026-01-05")
            np.testing.assert_allclose(actual["delay_probability"], expected["delay_probability"], rtol=0, atol=1e-12)
            self.assertEqual(actual["Reporting_Airline"].tolist(), expected["Reporting_Airline"].tolist())
            self.assertEqual(actual["DepTimeBlk"].tolist(), expected["DepTimeBlk"].tolist())

    def test_lookup_excludes_holdout_but_includes_cancellations(self):
        history = self.frame[self.frame["FlightDate"] < "2025-06-01"]
        lookup = self.artifact["lookup"]
        self.assertEqual(lookup["historical_flights"].sum(), len(history))
        self.assertEqual(lookup["cancelled_flights"].sum(), history["Cancelled"].sum())
        np.testing.assert_allclose(lookup["cancellation_rate"], lookup["cancelled_flights"] / lookup["historical_flights"])
        valid = history["Cancelled"].eq(0) & history["Diverted"].eq(0)
        self.assertEqual(lookup["completed_samples"].sum(), valid.sum())

    def test_date_features_use_bts_weekdays_and_no_outcomes(self):
        sample = self.frame.head(1).copy()
        sample["FlightDate"] = "2026-01-05"  # Monday
        features = booking_features(sample)
        self.assertEqual(features.iloc[0]["DayOfWeek"], "1")
        self.assertEqual(features.iloc[0]["Month"], "1")
        self.assertFalse({"ArrDelayGE15", "Cancelled", "Diverted"} & set(features))
        sample["Cancelled"], sample["ArrDelayGE15"] = 1, 1
        pd.testing.assert_frame_equal(features, booking_features(sample))

    def test_model_uses_regression_feature_specification(self):
        from regression.logistic_model import FEATURE_COLS
        encoder = self.artifact["pipeline"].named_steps["encoding"].named_transformers_["categorical"]
        self.assertEqual(list(encoder.feature_names_in_), FEATURE_COLS)
        self.assertEqual(self.artifact["pipeline"].named_steps["model"].C, 1e6)

    def test_missing_route_sparse_options_and_window(self):
        self.assertTrue(rank_options(self.artifact, "LAX", "XXX", "2026-01-05").empty)
        self.assertTrue(rank_options(self.artifact, "LAX", "JFK", "2026-01-05", min_samples=10_000).empty)
        ranked = rank_options(self.artifact, "LAX", "JFK", "2026-01-05", "0600-0659")
        self.assertEqual(set(ranked["DepTimeBlk"]), {"0600-0659"})
        with self.assertRaisesRegex(ValueError, "seasonal"):
            rank_options(self.artifact, "LAX", "JFK", "2026-12-01")

    def test_website_api_results_match_shared_scorer(self):
        import json
        from urllib.parse import urlencode
        from flight_explorer.web import create_app
        from tests_support import request
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model.joblib"
            joblib.dump(self.artifact, path)
            website = create_app(path)
            query = {"origin": "LAX", "destination": "JFK", "date": "2026-01-05", "window": "Any time"}
            status, _, body = request(website, "/api/search", urlencode(query))
            self.assertEqual(status, "200 OK")
            result = json.loads(body)
            expected = rank_options(self.artifact, "LAX", "JFK", "2026-01-05").head(10)
            np.testing.assert_allclose([row["delay_probability"] for row in result["rows"]], expected["delay_probability"], rtol=0, atol=1e-12)
            self.assertEqual([row["Reporting_Airline"] for row in result["rows"]], expected["Reporting_Airline"].tolist())
            self.assertEqual(result["table_html"].count('class="result-row'), len(expected))
            query["window"] = "0600-0659"
            status, _, body = request(website, "/api/search", urlencode(query))
            self.assertEqual(status, "200 OK")
            self.assertEqual({row["departure_label"] for row in json.loads(body)["rows"]}, {"6:00 AM to 6:59 AM"})

    def test_cause_reports_use_history_and_do_not_change_predictions(self):
        from flight_explorer.causes import CAUSE_COLUMNS
        frame = self.frame.copy()
        for column in CAUSE_COLUMNS:
            frame[column] = 0.0
        history = frame["FlightDate"] < "2025-06-01"
        frame.loc[history, "WeatherDelay"] = 20
        frame.loc[~history, "CarrierDelay"] = 1_000_000
        enriched = train_artifact(frame, "2025-05-31", min_samples=10)
        known = enriched["lookup"].query("cause_samples >= 30")
        self.assertFalse(known.empty)
        self.assertEqual(set(known["historical_cause"]), {"Extreme weather"})
        np.testing.assert_allclose(enriched["pipeline"].predict_proba(self.frame), self.artifact["pipeline"].predict_proba(self.frame), rtol=0, atol=0)


if __name__ == "__main__":
    unittest.main()
