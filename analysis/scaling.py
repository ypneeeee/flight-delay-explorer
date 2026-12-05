"""Measure how the main steps scale with data size (M3 criterion 3).

Run from the repo root, one fraction per fresh process so peak memory is clean:
    python analysis/scaling.py --data full_data_25q1_26q2.parquet
Writes reports/scaling/scaling.csv. Needs the full parquet; ~10-20 min total.
"""
import argparse
import csv
import resource
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # so `flight_explorer` imports when run as analysis/scaling.py

FRACTIONS = [0.01, 0.10, 1.00]



def peak_mb():
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return rss / (1024 * 1024) if sys.platform == "darwin" else rss / 1024


def child(data, frac):
    """Time each step on a `frac` sample of the data; print one CSV line per step."""
    import pandas as pd
    from flight_explorer.features import COLUMNS, build_lookup
    from flight_explorer.train import train_artifact

    rows = []

    def step(name, fn):
        t0 = time.perf_counter()
        out = fn()
        rows.append((name, time.perf_counter() - t0, peak_mb()))
        return out

    df = step("load_parquet", lambda: pd.read_parquet(data, columns=COLUMNS))  # only the 14 columns used
    if frac < 1:
        df = df.sample(frac=frac, random_state=42)  # fixed seed (NFR-03)
    n = len(df)
    step("build_lookup", lambda: build_lookup(df))
    # train_model includes its own build_lookup call, so it overlaps that step.
    # train_artifact caps training at 300,000 rows by default, so training time
    # flattens above that size. Report this in the write-up.
    step("train_model", lambda: train_artifact(df, "2026-03-31"))
    for name, sec, mb in rows:
        print(f"{frac},{n},{name},{sec:.2f},{mb:.0f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="full_data_25q1_26q2.parquet")
    ap.add_argument("--out", default="reports/scaling/scaling.csv")
    ap.add_argument("--child", type=float)
    ap.add_argument("--fractions", type=float, nargs="+", default=FRACTIONS)
    ap.add_argument("--skip-eda", action="store_true", help="skip timing the two EDA scripts")
    args = ap.parse_args()
    if args.child is not None:
        return child(args.data, args.child)

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for frac in args.fractions:
        print(f"fraction {frac} ...", flush=True)
        res = subprocess.run(
            [sys.executable, __file__, "--data", args.data, "--child", str(frac)],
            capture_output=True, text=True, cwd=ROOT)
        if res.returncode != 0:
            print(res.stderr)  # show the real error from the child process
            if res.returncode < 0:
                print(f"Child killed by signal {-res.returncode}; -9 usually means out of memory.")
            sys.exit(1)
        lines += [l.split(",") for l in res.stdout.strip().splitlines()]
        # EDA scripts are timed as whole subprocesses on the full file only.
    for script in ([] if args.skip_eda else ["analysis/preliminary_eda.py", "analysis/subset_eda.py"]):
        t0 = time.perf_counter()
        subprocess.run([sys.executable, script, "--data", args.data,
                        "--output", f"reports/scaling/tmp_{Path(script).stem}"],
                       check=True, cwd=ROOT)
        lines.append(["1.0", "", Path(script).stem, f"{time.perf_counter() - t0:.2f}", ""])
    with open(args.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["fraction", "rows", "step", "seconds", "peak_rss_mb"])
        w.writerows(lines)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
