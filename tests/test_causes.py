import unittest
import numpy as np
import pandas as pd

from flight_explorer.causes import CAUSE_COLUMNS, cause_totals, summarize_causes


class CauseTests(unittest.TestCase):
    def setUp(self):
        self.frame = pd.DataFrame({
            "Origin": ["LAX"] * 7, "Dest": ["JFK"] * 7,
            "Reporting_Airline": ["AA"] * 7, "DepTimeBlk": ["0600-0659"] * 7,
            "Cancelled": [0, 0, 0, 1, 0, 0, 0],
            "Diverted": [0, 0, 0, 0, 1, 0, 0],
            "ArrDelayGE15": [1, 1, 1, 1, 1, 0, 1],
            "CarrierDelay": [10, 10, np.nan, 900, 900, 900, 0],
            "WeatherDelay": [30, 50, 50, 0, 0, 0, 0],
            "NASDelay": 0, "SecurityDelay": 0, "LateAircraftDelay": 0,
        })

    def test_denominator_is_reported_minutes_not_flight_count(self):
        totals = cause_totals(self.frame)
        result = summarize_causes(totals, min_samples=2).iloc[0]
        self.assertEqual(result["cause_samples"], 2)
        self.assertEqual(result["historical_cause"], "Extreme weather")
        self.assertAlmostEqual(result["cause_share"], 80 / 100)
        self.assertEqual(totals[CAUSE_COLUMNS].sum(axis=1).iloc[0], 100)

    def test_low_support_missing_columns_and_ties(self):
        result = summarize_causes(cause_totals(self.frame)).iloc[0]
        self.assertEqual(result["historical_cause"], "Insufficient cause data")
        self.assertTrue(np.isnan(result["cause_share"]))
        self.assertTrue(cause_totals(self.frame.drop(columns=CAUSE_COLUMNS)).empty)
        tied = self.frame.head(1).copy()
        tied["WeatherDelay"] = 10
        result = summarize_causes(cause_totals(tied), min_samples=1).iloc[0]
        self.assertIn("(tie)", result["historical_cause"])
        self.assertAlmostEqual(result["cause_share"], .5)

    def test_negative_or_infinite_reports_are_excluded(self):
        self.frame["WeatherDelay"] = self.frame["WeatherDelay"].astype(float)
        self.frame.loc[0, "CarrierDelay"] = -1
        self.frame.loc[1, "WeatherDelay"] = np.inf
        self.assertTrue(cause_totals(self.frame).empty)
