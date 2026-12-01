"""Data contracts runnable with pandas/numpy alone."""
import unittest

import numpy as np
import pandas as pd

from flight_explorer.features import booking_features, build_lookup, modelable


class FeatureTests(unittest.TestCase):
    def setUp(self):
        self.frame = pd.DataFrame({
            "Origin": ["LAX"] * 6, "Dest": ["JFK"] * 6,
            "Reporting_Airline": ["AA"] * 6, "DepTimeBlk": ["0600-0659"] * 6,
            "FlightDate": pd.to_datetime(["2026-01-05"] * 6),
            "Distance": [2475., 2475., 2475., 2475., 2475., np.inf],
            "Cancelled": [0, 0, 1, 0, 0, 0], "Diverted": [0, 0, 0, 1, 0, 0],
            "ArrDelayGE15": [0, 1, np.nan, np.nan, np.nan, 1],
        })

    def test_booking_date_and_leakage_contract(self):
        features = booking_features(self.frame.head(1))
        self.assertEqual(features["Month"].iloc[0], "1")
        self.assertEqual(features["DayOfWeek"].iloc[0], "1")
        self.assertNotIn("Cancelled", features)
        self.assertNotIn("ArrDelayGE15", features)
        self.assertEqual(features["Dest"].iloc[0], "JFK")
        self.assertAlmostEqual(features["LogDist"].iloc[0], np.log1p(2475))

    def test_counts_include_cancelled_and_diverted_flights(self):
        before = self.frame.copy(deep=True)
        lookup = build_lookup(self.frame)
        row = lookup.iloc[0]
        self.assertEqual(row["historical_flights"], 6)
        self.assertEqual(row["completed_samples"], 2)
        self.assertEqual(row["cancelled_flights"], 1)
        self.assertAlmostEqual(row["cancellation_rate"], 1 / 6)
        self.assertEqual(row["Distance"], 2475.)
        pd.testing.assert_frame_equal(before, self.frame)

    def test_filters_invalid_outcomes_and_features(self):
        self.assertEqual(modelable(self.frame).tolist(), [True, True, False, False, False, False])
        self.frame.loc[0, "Dest"] = None
        self.assertFalse(modelable(self.frame).iloc[0])


if __name__ == "__main__":
    unittest.main()
