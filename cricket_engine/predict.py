"""Load a trusted local model and generate a field recommendation."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from .data import Encoder, CATEGORICAL, NUMERIC, N_SPATIAL
from .model import ShotNetwork, probabilities
from .optimizer import optimize_field
from .pitch import PITCH_FIELDS, venue_key


class Engine:
    def __init__(self, path='artifacts/t20'):
        path = Path(path)
        self.encoder = Encoder.restore(json.loads((path/'encoder.json').read_text()))
        self.report = json.loads((path/'metrics.json').read_text())
        self.net = ShotNetwork(self.encoder)
        self.net.load_state_dict(torch.load(path/'model.pt', map_location='cpu', weights_only=True))
        self.net.eval()
        self.support = pd.read_csv(path/'matchup_support.csv')
        profiles = path/'pitch_profiles.json'
        self.pitch_profiles = json.loads(profiles.read_text()) if profiles.exists() else {}

    def pitch_profile(self, ground):
        return self.pitch_profiles.get(venue_key(ground))

    def recommend(self, context, **settings):
        if not 1 <= float(context.get('over', 1)) <= 20:
            raise ValueError('Use an ordinary T20 over number from 1 to 20.')
        if float(context.get('inns', 1)) not in (1,2):
            raise ValueError('Innings must be 1 or 2.')
        profile = self.pitch_profile(context.get('ground', ''))
        enriched = {**(profile or {}), **context}
        row = {c: enriched.get(c, '<unknown>') for c in self.encoder.categorical}
        row.update({c:context.get(c, 1) for c in NUMERIC})
        encoded = self.encoder.transform(pd.DataFrame([row]))
        p = {k:v[0] for k,v in probabilities(self.net, encoded, self.report['temperatures']).items()}
        settings.setdefault('batting_hand', row.get('batsmanHand', 'right'))
        result = optimize_field(p['joint'], self.encoder.radial_centers, **settings)
        s = self.support
        matched = s[(s.batsman.str.casefold() == str(row['batsman']).strip().casefold()) &
                    (s.bowler.str.casefold() == str(row['bowler']).strip().casefold())]
        result.update({'context':row, 'pitch_profile': profile, 'training_matchup_deliveries':int(matched.deliveries.sum()),
                       'pooled_inputs':[c for c,i in zip(self.encoder.categorical,encoded[0][0]) if i == 0],
                       'historical_wicket_probability':float(p['wicket'][1]),
                       'expected_runs_per_recorded_shot':float(p['joint'].reshape(N_SPATIAL,7,2).sum((0,2)) @ np.arange(7)),
                       'shot_type_probabilities':dict(zip(self.encoder.shots, p['shot'].astype(float).tolist())),
                       'units':'raw CSV units',
                       'warning':'Coverage proxies are assumption-based, not measured runs saved or causal wicket gains.'})
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', default='artifacts/t20'); parser.add_argument('--batter', required=True)
    parser.add_argument('--bowler', required=True); parser.add_argument('--over', type=int, default=10)
    parser.add_argument('--length', default='length ball'); parser.add_argument('--line', default='outside off')
    parser.add_argument('--variation', default='stock'); parser.add_argument('--max-outside', type=int, default=5)
    args = parser.parse_args()
    engine = Engine(args.model)
    print(json.dumps(engine.recommend({'batsman':args.batter, 'bowler':args.bowler, 'over':args.over,
          'length':args.length, 'line':args.line, 'variation':args.variation}, max_outside=args.max_outside), indent=2))

if __name__ == '__main__':
    main()
