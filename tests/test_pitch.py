import tempfile
import unittest
from pathlib import Path
import numpy as np
import pandas as pd
from cricket_engine.pitch import load_pitch, attach_pitch, venue_key, PITCH_FIELDS
from cricket_engine.data import Encoder, CATEGORICAL
from test_engine import fixture


class PitchTests(unittest.TestCase):
    def test_aliases(self):
        self.assertEqual(venue_key('M Chinnaswamy Stadium, Bengaluru'), venue_key('M. Chinnaswamy Stadium, Bengaluru'))
        self.assertEqual(venue_key('Zayed Cricket Stadium, Abu Dhabi'), venue_key('Sheikh Zayed Cricket Stadium, Abu Dhabi'))

    def test_exact_join_no_future_backfill_or_duplication(self):
        p=pd.DataFrame({'date':pd.to_datetime(['2021-04-01']), 'venue_key':['dubai'],
                        **{c:['low'] for c in PITCH_FIELDS}})
        d=pd.DataFrame({'date':pd.to_datetime(['2021-03-31','2021-04-01','2021-04-01']),
                        'ground':['Dubai International Cricket Stadium, Dubai']*3,
                        'competition':['IPL 2021','IPL 2021','Other T20']})
        got=attach_pitch(d,p)
        self.assertEqual(got.pitch_type.tolist(),['<unknown>','low','<unknown>'])
        self.assertEqual(len(got),len(d))

    def test_conflicting_profiles_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'pitch.csv'
            pd.DataFrame({'date':['2021-01-01']*2,'stadium':['Wankhede']*2,
                          **{c:['low','high'] for c in PITCH_FIELDS}}).to_csv(p,index=False)
            with self.assertRaises(ValueError): load_pitch(p)

    def test_encoder_extended_and_legacy(self):
        d=fixture()
        for c in PITCH_FIELDS:d[c]='low'
        e=Encoder().fit(d,CATEGORICAL+PITCH_FIELDS)
        restored=Encoder.restore(e.state())
        self.assertEqual(restored.transform(d)[0].shape[1],15)
        unseen=d.copy();unseen['pitch_type']='unseen'
        self.assertTrue((e.transform(unseen)[0][:,10]==0).all())
        old=Encoder().fit(d).state();old.pop('categorical')
        self.assertEqual(Encoder.restore(old).transform(d)[0].shape[1],10)
