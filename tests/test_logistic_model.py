"""Tests for analysis/logistic_model.py. Run with:  python -m unittest discover -s tests -v"""
import unittest

import numpy as np
import pandas as pd

from analysis import logistic_model as lm


def tiny_df():
    """8 hand-made rows: 2 cancelled, 1 diverted, 1 missing target -> 4 valid rows."""
    return pd.DataFrame({
        "Reporting_Airline": ["AA", "AA", "DL", "DL", "UA", "UA", "AA", "DL"],
        "Origin":            ["ATL", "ATL", "ATL", "ATL", "ATL", "XYZ", "ATL", "ATL"],
        "Month":             [1] * 8,
        "DayOfWeek":         [1, 2, 3, 4, 5, 6, 7, 1],
        "DepTimeBlk":        ["0600-0659"] * 8,
        "Distance":          [500.0] * 8,
        "FlightDate":        pd.date_range("2025-01-01", periods=8),
        "Cancelled":         [0, 0, 1, 1, 0, 0, 0, 0],
        "Diverted":          [0, 0, 0, 0, 0, 1, 0, 0],
        "ArrDelayGE15":      [1.0, 0.0, np.nan, np.nan, 1.0, np.nan, np.nan, 0.0],
    })
    # valid rows (index): 0, 1, 4, 7  -> 4 rows


def synthetic_df(n=6000, seed=0):
    """Airline A has a clearly higher delay probability than B (planted effect)."""
    rng = np.random.default_rng(seed)
    airline = rng.choice(["A", "B"], n)
    p = np.where(airline == "A", 0.35, 0.15)
    return pd.DataFrame({
        "Reporting_Airline": airline,
        "Origin": rng.choice(["ATL", "ORD", "LAX"], n),
        "Month": rng.choice([1, 2, 3], n),
        "DayOfWeek": rng.integers(1, 8, n),
        "DepTimeBlk": rng.choice(["0600-0659", "1800-1859"], n),
        "Distance": rng.uniform(200, 2000, n),
        "FlightDate": pd.to_datetime("2025-01-01") + pd.to_timedelta(rng.integers(0, 90, n), unit="D"),
        "Cancelled": 0, "Diverted": 0,
        "ArrDelayGE15": (rng.random(n) < p).astype(float),
    })


class UnitTests(unittest.TestCase):
    def test_ut1_filter(self): # Spec: UT-04
        df = tiny_df()
        before = df.copy()
        out = lm.prepare(df, min_origin_count=1)
        self.assertEqual(len(out), 4)
        self.assertTrue((out["Cancelled"] == 0).all() and (out["Diverted"] == 0).all())
        self.assertFalse(out["ArrDelayGE15"].isna().any())
        pd.testing.assert_frame_equal(df, before)  # input not modified

    def test_ut2_rare_origin_merge(self):
        s = pd.Series(["ATL"] * 5 + ["XYZ"])
        out = lm.merge_rare(s, min_count=2)
        self.assertEqual(out.tolist(), ["ATL"] * 5 + ["Other"])

    def test_ut3_no_leakage_columns(self): # Spec: UT-05
        df = lm.prepare(tiny_df(), min_origin_count=1)
        X = lm.build_X(df)
        for bad in lm.LEAKY_COLS:
            self.assertFalse(any(c.startswith(bad) for c in X.columns), bad)
        self.assertFalse(set(lm.FEATURE_COLS) & set(lm.LEAKY_COLS))

    def test_ut4_time_split(self):
        df = tiny_df()
        train, test = lm.time_split(df, "2025-01-04")
        self.assertEqual(len(train), 4)
        self.assertEqual(len(test), 4)

    def test_single_row_encoding_preserves_training_category(self):
        train = lm.prepare(tiny_df(), min_origin_count=1)
        encoded = lm.build_X(train)
        for index in train.index:
            single = lm.build_X(train.loc[[index]], columns=encoded.columns)
            pd.testing.assert_frame_equal(single, encoded.loc[[index]])

    def test_ut5_top_origins_subset(self):
        df = pd.DataFrame({"Origin": ["A"] * 3 + ["B"] * 2 + ["C"]})
        out = lm.top_origins_subset(df, n=2)
        self.assertEqual(set(out["Origin"]), {"A", "B"})


class FunctionalTests(unittest.TestCase):
    def test_ft1_end_to_end(self): # Spec: FT-04
        metrics, table = lm.fit_and_evaluate(synthetic_df(), "2025-02-15", min_origin_count=1)
        self.assertTrue({"variable", "odds_ratio", "ci_low", "ci_high"} <= set(table.columns))
        self.assertTrue(0.5 < metrics["auc"] < 1.0)

    def test_ft2_reproducible(self): # Spec: FT-05
        df = synthetic_df()
        _, t1 = lm.fit_and_evaluate(df, "2025-02-15", min_origin_count=1)
        _, t2 = lm.fit_and_evaluate(df, "2025-02-15", min_origin_count=1)
        np.testing.assert_allclose(t1["odds_ratio"].values, t2["odds_ratio"].values)

    def test_ft3_no_time_leakage(self):
        df = lm.prepare(synthetic_df(), min_origin_count=1)
        train, test = lm.time_split(df, "2025-02-15")
        self.assertLess(train["FlightDate"].max(), test["FlightDate"].min())

    def test_ft4_planted_effect(self):
        _, table = lm.fit_and_evaluate(synthetic_df(), "2025-02-15", min_origin_count=1)
        or_b = table.loc[table["variable"] == "Reporting_Airline_B", "odds_ratio"].iloc[0]
        # True odds ratio B vs A = (0.15/0.85)/(0.35/0.65) ~ 0.33, so clearly < 1
        self.assertLess(or_b, 0.5)
        self.assertGreater(or_b, 0.2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
