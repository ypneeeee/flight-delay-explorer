"""Historical reporting-carrier flight codes, grouped at website option level."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

KEYS = ['Origin', 'Dest', 'Reporting_Airline', 'DepTimeBlk']
NUMBER_COLUMN = 'Flight_Number_Reporting_Airline'


def summarize_flight_codes(frame):
    if NUMBER_COLUMN not in frame and 'Flight_Number_Reporting_Airlines' in frame:
        frame = frame.rename(columns={'Flight_Number_Reporting_Airlines': NUMBER_COLUMN})
    if NUMBER_COLUMN not in frame:
        return pd.DataFrame(columns=KEYS + ['flight_codes'])
    numbers = pd.to_numeric(frame[NUMBER_COLUMN], errors='coerce')
    valid = numbers.notna() & np.isfinite(numbers) & numbers.gt(0) & numbers.eq(np.floor(numbers))
    rows = frame.loc[valid, KEYS].copy()
    rows['number'] = numbers.loc[valid].astype('int64')
    # Drop missing keys and deduplicate repeated services across dates.
    rows = rows.dropna(subset=KEYS).drop_duplicates()
    rows['code'] = rows.Reporting_Airline.astype(str) + rows.number.astype(str)
    return rows.sort_values('number').groupby(KEYS, observed=True)['code'].agg(list).rename('flight_codes').reset_index()


def attach_codes(lookup, summary):
    result = lookup.drop(columns=['flight_codes'], errors='ignore').merge(summary, on=KEYS, how='left', validate='one_to_one')
    result['flight_codes'] = result['flight_codes'].map(lambda value: value if isinstance(value, list) else [])
    return result


def main():
    import joblib
    import pyarrow.parquet as pq
    from .model import DEFAULT_ARTIFACT, load_artifact
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=Path('full_data_25q1_26q2.parquet'))
    parser.add_argument('--artifact', type=Path, default=DEFAULT_ARTIFACT)
    args = parser.parse_args()
    bundle = load_artifact(args.artifact)
    start = pd.Timestamp(bundle['metadata']['history_start'])
    stop = pd.Timestamp(bundle['metadata']['history_end']) + pd.Timedelta(days=1)
    origins = set(bundle['lookup'].Origin)
    parts = []
    for batch in pq.ParquetFile(args.data).iter_batches(batch_size=250_000, columns=KEYS+[NUMBER_COLUMN,'FlightDate']):
        frame = batch.to_pandas()
        dates = pd.to_datetime(frame.FlightDate)
        frame = frame.loc[dates.ge(start) & dates.lt(stop) & frame.Origin.isin(origins)]
        # Deduplicate within batches before combining; no individual dates exported.
        parts.append(frame[KEYS+[NUMBER_COLUMN]].drop_duplicates())
    summary = summarize_flight_codes(pd.concat(parts, ignore_index=True))
    if summary.empty:
        raise ValueError('No historical flight numbers found; bundle unchanged.')
    bundle['lookup'] = attach_codes(bundle['lookup'], summary)
    temporary = args.artifact.with_suffix('.tmp')
    joblib.dump(bundle, temporary, compress=3)
    temporary.replace(args.artifact)
    print(f'Added historical flight codes to {len(summary):,} options without refitting.')


if __name__ == '__main__':
    main()
