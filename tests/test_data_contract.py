"""Input-data contract tests (M3: type, range, missing-value checks).

Two layers:
  * MiniContract runs in CI on tests/fixtures/mini.parquet (11 rows, but all 41 columns).
  * FullContract runs only when the full parquet is present (skipped in CI).
Spec: NFR-01 (delay definition, null handling), FR-01 (eligible-flight denominator).
"""
import unittest
from pathlib import Path

import pandas as pd

from flight_explorer.features import COLUMNS

ROOT = Path(__file__).resolve().parent.parent
MINI = ROOT / "tests" / "fixtures" / "mini.parquet"
FULL = ROOT / "full_data_25q1_26q2.parquet"

EXPECTED_COLUMNS = 41
REQUIRED = sorted(set(COLUMNS) | {"ArrDelayMinutes", "ArrDelayGE30", "ArrDelayGE45", "ArrDel15"})
# The 19 BTS departure-time blocks.
DEP_BLOCKS = {"0001-0559"} | {f"{h:02d}00-{h:02d}59" for h in range(6, 24)}
DATE_MIN, DATE_MAX = pd.Timestamp("2025-01-01"), pd.Timestamp("2026-06-30")


class ContractChecks:
    """Shared checks; subclasses set `cls.df` (all columns) in setUpClass."""

    check_dates = True

    def test_column_count_and_required_columns(self):
        self.assertEqual(self.df.shape[1], EXPECTED_COLUMNS)
        missing = [c for c in REQUIRED if c not in self.df.columns]
        self.assertEqual(missing, [], f"missing required columns: {missing}")

    def test_types(self):
        d = self.df
        self.assertTrue(pd.api.types.is_numeric_dtype(d["Distance"]))
        self.assertTrue(pd.api.types.is_numeric_dtype(d["ArrDelayMinutes"]))
        self.assertTrue(pd.api.types.is_datetime64_any_dtype(pd.to_datetime(d["FlightDate"])))

    def test_flags_are_binary_or_null(self):
        d = self.df
        for col in ("Cancelled", "Diverted"):
            self.assertTrue(d[col].isin([0, 1]).all(), col)  # no nulls allowed here
        for col in ("ArrDelayGE15", "ArrDelayGE30", "ArrDelayGE45"):
            self.assertTrue(d[col].dropna().isin([0, 1]).all(), col)

    def test_distance_positive(self):
        self.assertTrue(self.df["Distance"].dropna().gt(0).all())

    def test_departure_blocks_are_valid(self):
        bad = set(self.df["DepTimeBlk"].dropna().unique()) - DEP_BLOCKS
        self.assertEqual(bad, set(), f"unexpected DepTimeBlk values: {sorted(bad)}")

    def test_cancelled_and_diverted_have_null_labels(self):
        d = self.df
        excluded = d[(d["Cancelled"] == 1) | (d["Diverted"] == 1)]
        for col in ("ArrDelayMinutes", "ArrDelayGE15"):
            self.assertTrue(excluded[col].isna().all(), f"{col} must be null for cancelled/diverted")

    def test_date_range(self):
        dates = pd.to_datetime(self.df["FlightDate"])
        self.assertTrue(dates.notna().all())
        self.assertGreaterEqual(dates.min(), DATE_MIN)
        self.assertLessEqual(dates.max(), DATE_MAX)


class MiniContract(ContractChecks, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = pd.read_parquet(MINI)


@unittest.skipUnless(FULL.exists(), "full parquet not present (skipped in CI)")
class FullContract(ContractChecks, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = pd.read_parquet(FULL)  # all 41 columns; needs several GB of RAM

    def test_row_count(self):
        self.assertEqual(len(self.df), 10_489_992)


if __name__ == "__main__":
    unittest.main()
