"""Export trusted trained artifacts and display assets for the NumPy web runtime."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import numpy as np
import pandas as pd
import torch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cricket_engine.data import canonical
from cricket_engine.ground_geometry import trace_ground

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'vercel_app'
MODEL = ROOT / 'artifacts/t20'

def main():
    state = torch.load(MODEL/'model.pt', map_location='cpu', weights_only=True)
    np.savez_compressed(DEST/'model/weights.npz', **{k:v.numpy() for k,v in state.items()})
    encoder = json.loads((MODEL/'encoder.json').read_text())
    encoder.setdefault('categorical', list(encoder['vocabs']))
    report = json.loads((MODEL/'metrics.json').read_text())
    support = pd.read_csv(MODEL/'matchup_support.csv')
    counts = {f'{str(r.batsman).strip().casefold()}\t{str(r.bowler).strip().casefold()}':int(r.deliveries)
              for r in support.itertuples()}
    data = pd.read_csv(ROOT/'cricket_data.csv', usecols=['batsman','batsmanHand','bowler','bowlerType']).apply(canonical)
    traits = {}
    for player,trait in [('batsman','batsmanHand'),('bowler','bowlerType')]:
        known = data[(data[player]!='<unknown>') & (data[trait]!='<unknown>')]
        rows = known.groupby([player,trait]).size().reset_index(name='count')
        traits[trait] = rows.sort_values(['count',trait], ascending=[False,True]).drop_duplicates(player).set_index(player)[trait].to_dict()
    overlays = {}
    for entry in json.loads((ROOT/'cricket_ground_overlays/manifest.json').read_text()):
        source = ROOT/'cricket_ground_overlays'/entry.get('png','')
        if entry['status'] != 'available' or not source.is_file():
            continue
        geometry = trace_ground(source)
        shutil.copy2(source, DEST/'public/assets'/source.name)
        overlays[entry['ground'].strip().casefold()] = {**geometry, **{k:entry[k] for k in ['ground','source','author','license','license_url']}, 'image':'/assets/'+source.name}
    shutil.copy2(ROOT/'cricket_ground_overlays/fallback_field.svg',DEST/'public/assets/fallback_field.svg')
    pitch_path = MODEL/'pitch_profiles.json'
    config = {'encoder':encoder,'temperatures':report['temperatures'],'support':counts,'overlays':overlays,
              'pitch_profiles':json.loads(pitch_path.read_text()) if pitch_path.exists() else {}}
    (DEST/'model/config.json').write_text(json.dumps(config))
    public = {'options':{k:sorted(v for v in values if v!='<unknown>') for k,values in encoder['vocabs'].items()},
              'traits':traits,'overlays':overlays, 'radial_edges':encoder['radial_edges'],
              'radial_centers':encoder['radial_centers'], 'pitch_profiles':config['pitch_profiles'],
              'evaluation':{k:report[k] for k in ['audit','test_neural','test_training_prior','limitations'] if k in report}}
    (DEST/'public/config.json').write_text(json.dumps(public))
    # Keep the production optimizer identical to the local implementation, without pandas.
    optimizer = (ROOT/'cricket_engine/optimizer.py').read_text().replace('from .data import N_ANGLES, N_SPATIAL','N_ANGLES, N_SPATIAL = 12, 36').replace('from .field_names import','from field_names import')
    (DEST/'optimizer.py').write_text(optimizer)
    shutil.copy2(ROOT/'cricket_engine/field_names.py',DEST/'field_names.py')
    (DEST/'model/provenance.json').write_text(json.dumps({'source':'artifacts/t20/model.pt','sha256':hashlib.sha256((MODEL/'model.pt').read_bytes()).hexdigest(),'retrained':False},indent=2))
    print('Exported trained weights, metadata, player traits and stadium assets.')

if __name__ == '__main__':
    main()
