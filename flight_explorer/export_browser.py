"""Export fitted predictions and aggregated history for static hosting."""
import argparse
import hashlib
import json
import shutil
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from .model import DEFAULT_ARTIFACT, load_artifact
from .presentation import AIRLINES, format_departure_window

ROOT = Path(__file__).resolve().parents[1]


def options_payload(bundle):
    """Browser controls and coverage come from the actual historical lookup."""
    lookup, meta = bundle['lookup'], bundle['metadata']
    origins = sorted(lookup['Origin'].unique().tolist())
    windows = ['Any time'] + sorted(lookup['DepTimeBlk'].unique().tolist())
    return {'status': 'ready', 'origins': origins,
            'destinations': sorted(set(origins) | set(lookup['Dest'].unique())),
            'windows': [{'value': value, 'label': format_departure_window(value)} for value in windows],
            'metadata': {key: meta[key] for key in ['history_start', 'history_end', 'training_rows', 'min_samples']}}


def export(bundle, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    lookup = bundle['lookup'].copy()
    encoder = bundle['pipeline'].named_steps['encoding'].named_transformers_['categorical']
    for column, known in zip(encoder.feature_names_in_, encoder.categories_):
        if column in ['Origin', 'Reporting_Airline', 'DepTimeBlk']:
            lookup = lookup[lookup[column].astype(str).isin(known)]
    lookup = lookup[lookup.completed_samples.ge(bundle['metadata']['min_samples'])].copy()
    # Jan 6, 2025 is Monday. Evaluate the fitted pipeline, including its scaler,
    # without rounding coefficients or refitting anything.
    lookup['FlightDate'] = pd.Timestamp('2025-01-06')
    lookup['logit'] = bundle['pipeline'].decision_function(lookup)
    probe = lookup.head(1).copy()
    baseline = float(bundle['pipeline'].decision_function(probe)[0])
    def offset(day):
        probe['FlightDate'] = pd.Timestamp(day)
        return float(bundle['pipeline'].decision_function(probe)[0]) - baseline
    months = {str(m): offset(f'2025-{m:02d}-06') for m in range(1, 13)}
    weekdays = {str(d): offset(f'2025-01-{5+d:02d}') for d in range(1, 8)}
    # Month probes may land on another weekday: subtract that weekday effect.
    for m in months:
        day = pd.Timestamp(f'2025-{int(m):02d}-06').dayofweek + 1
        months[m] -= weekdays[str(day)]
    lookup = lookup.drop(columns=['FlightDate'])
    data_dir = output / 'data'
    data_dir.mkdir(exist_ok=True)
    manifest = options_payload(bundle)
    manifest.update(month_offsets=months, weekday_offsets=weekdays,
                    columns=lookup.columns.tolist(), months=bundle['metadata']['months'], airlines={k: asdict(v) for k,v in AIRLINES.items()}, shards={})
    for origin, group in lookup.groupby('Origin', sort=True):
        # Store column names once instead of repeating them for every row.
        payload = group.to_json(orient='values', double_precision=15)
        name = f'{origin}-{hashlib.sha256(payload.encode()).hexdigest()[:12]}.json'
        (data_dir / name).write_text(payload)
        manifest['shards'][origin] = name
    (data_dir / 'manifest.json').write_text(json.dumps(manifest, allow_nan=False))
    shutil.copytree(ROOT / 'styles', output / 'styles', dirs_exist_ok=True)
    (output / 'website').mkdir(exist_ok=True)
    for name in ['app.js', 'scoring.js']:
        shutil.copyfile(ROOT / 'website' / name, output / 'website' / name)
    shutil.copyfile(ROOT / 'sunsetview.png', output / 'sunsetview.png')
    html = (ROOT / 'website/index.html').read_text().replace('../styles/', './styles/')
    # Version asset URLs so cached pre-optimization scripts cannot decode new
    # compact arrays as records (or vice versa) after a Pages deployment.
    for asset in ['website/scoring.js', 'website/app.js', 'styles/tokens.css', 'styles/app.css']:
        digest = hashlib.sha256((output / asset).read_bytes()).hexdigest()[:12]
        html = html.replace(f'./{asset}"', f'./{asset}?v={digest}"')
    (output / 'index.html').write_text(html)
    (output / '.nojekyll').touch()
    # Remove only generated stale shards; retain any unrelated files.
    active = set(manifest['shards'].values()) | {'manifest.json'}
    for old in data_dir.glob('*-????????????.json'):
        if old.name not in active:
            old.unlink()
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, default=DEFAULT_ARTIFACT)
    parser.add_argument('--output', type=Path, default=ROOT / 'docs')
    args = parser.parse_args()
    export(load_artifact(args.artifact), args.output)
    print(f'Browser website exported to {args.output}')


if __name__ == '__main__':
    main()
