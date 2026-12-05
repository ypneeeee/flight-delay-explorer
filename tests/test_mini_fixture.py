"""Tests built on tests/fixtures/mini.parquet (11 hand-designed flights).

Expected values are hand-computed; see analysis/make_mini_fixture.py.
  LAX->SAN, AA: 7 rows = delays 14, 15, 30, 45, missing, cancelled, diverted
                -> 4 eligible, 3 late (>= 15 min), rate 75%
  SAN->LAX, DL: 2 rows (20 min, 0 min) -> 2 eligible, 1 late
"""
import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from flight_explorer.features import build_lookup, modelable
from flight_explorer.model import new_pipeline, rank_options

try:
    import duckdb
except ImportError:  # EDA tests need duckdb; skip instead of failing
    duckdb = None

ROOT = Path(__file__).resolve().parent.parent
MINI = ROOT / "tests" / "fixtures" / "mini.parquet"
FULL = ROOT / "full_data_25q1_26q2.parquet"


def mini():
    return pd.read_parquet(MINI)


def lax_san_aa(df):
    return df[(df.Origin == "LAX") & (df.Dest == "SAN") & (df.Reporting_Airline == "AA")]


class UT01EligibleDelayRate(unittest.TestCase):
    """UT-01 [FR-01, NFR-01]: cancelled/diverted/unlabeled flights leave the denominator."""

    def test_denominator_excludes_cancelled_diverted_and_unlabeled(self):
        aa = lax_san_aa(mini())
        self.assertEqual(len(aa), 7)
        eligible = aa[modelable(aa)]
        self.assertEqual(len(eligible), 4)
        self.assertEqual(int(eligible.ArrDelayGE15.sum()), 3)
        self.assertAlmostEqual(eligible.ArrDelayGE15.mean(), 0.75)

    @unittest.skipIf(duckdb is None, "duckdb not installed")
    def test_eda_sql_rule_gives_same_rate(self):
        from analysis.subset_eda import ARRIVAL_ELIGIBLE  # the rule the EDA really uses
        rate = duckdb.execute(
            f"SELECT AVG(ArrDel15) FILTER (WHERE {ARRIVAL_ELIGIBLE}) "
            f"FROM read_parquet('{MINI.as_posix()}') "
            "WHERE Origin='LAX' AND Dest='SAN' AND Reporting_Airline='AA'"
        ).fetchone()[0]
        self.assertAlmostEqual(rate, 0.75)


class UT02ThresholdAndNullHandling(unittest.TestCase):
    """UT-02 [NFR-01]: 14 -> not late, 15/30/45 -> late at each level, missing stays missing.

    Note: the flags come precomputed in the data, so this checks the data's flag
    columns, not code in this repo.
    """

    def test_boundary_values(self):
        aa = lax_san_aa(mini())
        expected = {14: (0, 0, 0), 15: (1, 0, 0), 30: (1, 1, 0), 45: (1, 1, 1)}
        for minutes, flags in expected.items():
            row = aa[aa.ArrDelayMinutes == minutes]
            self.assertEqual(len(row), 1, f"expected one {minutes}-minute row")
            got = tuple(int(row[c].iloc[0]) for c in ("ArrDelayGE15", "ArrDelayGE30", "ArrDelayGE45"))
            self.assertEqual(got, flags, f"{minutes} minutes")

    def test_missing_delay_stays_missing(self):
        aa = lax_san_aa(mini())
        missing = aa[aa.ArrDelayMinutes.isna()]
        self.assertEqual(len(missing), 3)  # unlabeled, cancelled, diverted
        for col in ("ArrDelayGE15", "ArrDelayGE30", "ArrDelayGE45"):
            self.assertTrue(missing[col].isna().all(), f"{col} must stay NULL, not 0")


class UT03RouteFiltering(unittest.TestCase):
    """UT-03 [FR-03]: routes are directional; reverse and unrelated routes never appear."""

    @classmethod
    def setUpClass(cls):
        df = mini()
        train = df[modelable(df)]
        pipeline = new_pipeline()
        pipeline.fit(train, train.ArrDelayGE15.astype(int))
        cls.artifact = {
            "pipeline": pipeline,
            "lookup": build_lookup(df),
            "metadata": {"months": [1], "min_samples": 1},
        }

    def test_san_to_lax_returns_only_san_to_lax(self):
        out = rank_options(self.artifact, "SAN", "LAX", "2025-01-20")
        self.assertEqual(set(zip(out.Origin, out.Dest)), {("SAN", "LAX")})
        self.assertEqual(list(out.Reporting_Airline), ["DL"])

    def test_reverse_route_is_different(self):
        out = rank_options(self.artifact, "LAX", "SAN", "2025-01-20")
        self.assertEqual(set(zip(out.Origin, out.Dest)), {("LAX", "SAN")})
        self.assertEqual(list(out.Reporting_Airline), ["AA"])

    def test_missing_route_returns_no_options(self):
        self.assertTrue(rank_options(self.artifact, "SAN", "SFO", "2025-01-20").empty)

    def test_probabilities_are_valid(self):
        out = rank_options(self.artifact, "SAN", "LAX", "2025-01-20")
        self.assertTrue(out.delay_probability.between(0, 1).all())


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@unittest.skipIf(duckdb is None, "duckdb not installed")
class FT01EdaArtifacts(unittest.TestCase):
    """FT-01 [FR-01, FR-02]: each EDA script writes 6 PNGs, a report and CSVs; source data unchanged."""

    def run_script(self, data, script, out_dir, *extra):
        result = subprocess.run(
            [sys.executable, script, "--data", str(data), "--output", str(out_dir), *extra],
            cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])

    def check_outputs(self, out_dir, report_name):
        self.assertEqual(len(list(out_dir.rglob("*.png"))), 6)
        self.assertTrue((out_dir / report_name).is_file())
        self.assertGreaterEqual(len(list(out_dir.rglob("*.csv"))), 1)

    def test_focused_eda_on_mini(self):
        before = sha256(MINI)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "subset"
            self.run_script(MINI, "analysis/subset_eda.py", out,
                            "--min-airline-flights", "1", "--min-time-block-flights", "1")
            self.check_outputs(out, "subset_eda.md")
        self.assertEqual(sha256(MINI), before, "source data must not change")

    @unittest.expectedFailure
    def test_nationwide_eda_on_mini(self):
        """KNOWN LIMITATION: preliminary_eda.py ranks airlines only if they have >= 100,000
        flights (hard-coded, no CLI option), so it crashes on an 11-row input. Remove
        expectedFailure if the threshold becomes configurable."""
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "prelim"
            self.run_script(MINI, "analysis/preliminary_eda.py", out)
            self.check_outputs(out, "preliminary_eda.md")

    @unittest.skipUnless(FULL.exists(), "full parquet not present (skipped in CI)")
    def test_both_pipelines_on_full_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            prelim, subset = Path(tmp) / "prelim", Path(tmp) / "subset"
            self.run_script(FULL, "analysis/preliminary_eda.py", prelim)
            self.run_script(FULL, "analysis/subset_eda.py", subset)
            self.check_outputs(prelim, "preliminary_eda.md")
            self.check_outputs(subset, "subset_eda.md")


@unittest.skipUnless(FULL.exists(), "full parquet not present (skipped in CI)")
class FullDataChecks(unittest.TestCase):
    """Input-data validation on the real file (types, ranges, missing values)."""

    @classmethod
    def setUpClass(cls):
        cls.df = pd.read_parquet(FULL, columns=["ArrDelayMinutes", "ArrDelayGE15", "Distance", "Cancelled"])

    def test_flag_matches_minutes_and_null_stays_null(self):
        d = self.df
        labeled = d.ArrDelayMinutes.notna()
        self.assertTrue(d.ArrDelayGE15[labeled].notna().all())
        self.assertTrue(((d.ArrDelayMinutes[labeled] >= 15).astype(int) == d.ArrDelayGE15[labeled]).all())
        self.assertTrue(d.ArrDelayGE15[~labeled].isna().all())

    def test_ranges(self):
        d = self.df
        self.assertTrue(d.Distance.dropna().ge(0).all())
        self.assertTrue(d.ArrDelayMinutes.dropna().ge(0).all())
        self.assertTrue(d.Cancelled.isin([0, 1]).all())


if __name__ == "__main__":
    unittest.main()
