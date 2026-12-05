"""Build tests/fixtures/mini.parquet: ~14 hand-specified rows for CI (UT-01/02, FT-01).

    python analysis/make_mini_fixture.py --data full_data_25q1_26q2.parquet

Copies one real row as a template (so all 41 columns and dtypes exist), then
overrides the fields that matter. Expected results are in EXPECTED below.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

# (Origin, Dest, airline, FlightDate, DepTimeBlk, ArrDelayMinutes, Cancelled, Diverted)
SPEC = [
    ("LAX", "SAN", "AA", "2025-01-10", "0600-0659", 14,     0, 0),  # just under 15 -> not late
    ("LAX", "SAN", "AA", "2025-01-11", "0600-0659", 15,     0, 0),  # exactly 15 -> late
    ("LAX", "SAN", "AA", "2025-01-12", "0600-0659", 30,     0, 0),  # late, GE30
    ("LAX", "SAN", "AA", "2025-01-13", "0600-0659", 45,     0, 0),  # late, GE30, GE45
    ("LAX", "SAN", "AA", "2025-01-14", "0600-0659", np.nan, 0, 0),  # missing label: excluded, stays NULL
    ("LAX", "SAN", "AA", "2025-01-15", "0600-0659", np.nan, 1, 0),  # cancelled: excluded from delay rate
    ("LAX", "SAN", "AA", "2025-01-16", "0600-0659", np.nan, 0, 1),  # diverted: excluded
    ("SAN", "LAX", "DL", "2025-01-10", "1800-1859", 20,     0, 0),  # reverse direction
    ("SAN", "LAX", "DL", "2025-01-11", "1800-1859", 0,      0, 0),
    ("LAX", "SFO", "UA", "2025-01-10", "0700-0759", 5,      0, 0),  # other destination
    ("JFK", "BOS", "B6", "2025-01-10", "0900-0959", 60,     0, 0),  # outside LAX/SAN
]
# Hand-computed. LAX->SAN AA: 4 eligible rows (14,15,30,45); late(>=15)=3 -> 75%.
# Cancelled flights = 1 of 7 AA rows (14.3%). SAN->LAX only: 2 DL rows, 1 late -> 50%.
EXPECTED = {"AA_LAX_SAN_eligible": 4, "AA_LAX_SAN_late": 3, "SAN_LAX_rows": 2}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", default="tests/fixtures/mini.parquet")
    args = ap.parse_args()

    template = pd.read_parquet(args.data).head(1)
    rows = []
    for o, d, al, date, blk, delay, canc, div in SPEC:
        r = template.copy()
        r["Origin"], r["Dest"], r["Reporting_Airline"] = o, d, al
        r["FlightDate"] = pd.Timestamp(date)
        r["Month"] = pd.Timestamp(date).month
        r["DayOfWeek"] = pd.Timestamp(date).dayofweek + 1
        r["DepTimeBlk"] = blk
        r["Cancelled"], r["Diverted"] = float(canc), float(div)
        r["ArrDelayMinutes"] = delay
        for k in (15, 30, 45):  # nullable flags: missing delay stays missing
            r[f"ArrDelayGE{k}"] = np.nan if np.isnan(delay) else float(delay >= k)
        if "ArrDel15" in r:
            r["ArrDel15"] = r["ArrDelayGE15"]
        rows.append(r)
    out = pd.concat(rows, ignore_index=True).astype(template.dtypes.to_dict(), errors="ignore")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(args.out, index=False)
    print(f"wrote {args.out}: {len(out)} rows. Expected: {EXPECTED}")


if __name__ == "__main__":
    main()
