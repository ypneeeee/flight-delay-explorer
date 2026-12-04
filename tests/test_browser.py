"""Compare browser probabilities against the fitted Python pipeline."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from flight_explorer.export_browser import export
from flight_explorer.model import DEFAULT_ARTIFACT, load_artifact, rank_options

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which('node')
ARTIFACT = Path(DEFAULT_ARTIFACT)


@unittest.skipUnless(NODE, 'node not on PATH (skipped in CI)')
@unittest.skipUnless(ARTIFACT.exists(), 'trained model artifact not present (skipped in CI)')
class BrowserParityTests(unittest.TestCase):
    def test_exported_browser_model_matches_saved_pipeline(self):
        bundle = load_artifact()
        with tempfile.TemporaryDirectory() as directory:
            manifest = export(bundle, directory)
            cases = []
            # Real fitted model, all months and weekdays, multiple origins/routes.
            for origin, destination in [('LAX','JFK'), ('SAN','SFO'), ('JFK','LAX')]:
                history = json.loads((Path(directory)/'data'/manifest['shards'][origin]).read_text())
                for month in bundle['metadata']['months']:
                    for day in range(1,8):
                        date=f'2026-{int(month):02d}-{day:02d}'
                        for window in ['Any time','0600-0659']:
                            filters=dict(origin=origin,destination=destination,date=date,window=window)
                            all_options=rank_options(bundle,origin,destination,date,window)
                            expected=all_options.head(10)
                            cancellation=all_options.sort_values(['cancellation_rate','delay_probability','Reporting_Airline','DepTimeBlk'],kind='stable').head(10)
                            cases.append(dict(filters=dict(filters,sort='cancellation_rate'),history=history,expected=json.loads(cancellation.to_json(orient='records',double_precision=15))))
                            cases.append(dict(filters=filters,history=history,expected=json.loads(expected.to_json(orient='records',double_precision=15))))
            fixture=Path(directory)/'cases.json'
            fixture.write_text(json.dumps(dict(manifest=manifest,cases=cases)))
            script="""
const fs=require('fs'), scoring=require(process.argv[1]);
const {manifest,cases}=JSON.parse(fs.readFileSync(process.argv[2]));
let max=0;
for(const c of cases){
 const actual=scoring.rank(manifest,c.history,c.filters);
 if(actual.length!==c.expected.length) throw Error('Row count mismatch');
 actual.forEach((r,i)=>{
  const e=c.expected[i];
  if(r.Reporting_Airline!==e.Reporting_Airline || r.DepTimeBlk!==e.DepTimeBlk) throw Error('Ranking mismatch');
  max=Math.max(max,Math.abs(r.delay_probability-e.delay_probability));
 });
 if(actual.length && !scoring.render(manifest,actual).includes('class="flight-results"')) throw Error('No table');
}
const example={Reporting_Airline:'AA',airline_name:'American Airlines',departure_label:'6:00 AM to 6:59 AM',delay_probability:.1,cancellation_rate:.01,completed_samples:100,historical_flights:101,flight_codes:['AA1','AA2','AA3','AA4']};
const html=scoring.render(manifest,[example]);
if(!html.includes('Historical codes: AA1, AA2, AA3') || !html.includes('Show all 4 codes') || !html.includes('AA4')) throw Error('Flight codes missing');
if(!scoring.csv([example]).includes('AA1,AA2,AA3,AA4')) throw Error('CSV flight codes missing');
if(max>1e-12) throw Error('Probability error '+max);
console.log(JSON.stringify({cases:cases.length,max_error:max}));
"""
            result=subprocess.run([NODE,'-e',script,str(ROOT/'website/scoring.js'),str(fixture)],check=True,capture_output=True,text=True)
            print(result.stdout.strip())
