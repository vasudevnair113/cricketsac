import unittest
import numpy as np
import pandas as pd
from cricket_engine.data import Encoder, CATEGORICAL, split_dates, N_JOINT
from cricket_engine.optimizer import optimize_field, polar_xy


def fixture():
    df = pd.DataFrame({c:['known']*20 for c in CATEGORICAL})
    df['over'] = np.arange(20)+1; df['inns'] = 1
    df['shot_angle'] = np.arange(20)*20.; df['shot_magnitude'] = np.arange(20)*8.+1
    df['runs_scored'] = 1; df['is_wicket'] = 0; df['shot_type'] = 'drive'; df['elevation'] = 'grounded'
    df['date'] = pd.date_range('2020-01-01', periods=20); df['fixtureId'] = np.arange(20)
    return df


class DataTests(unittest.TestCase):
    def test_holdout_and_unknowns(self):
        df = fixture(); train,val,test = split_dates(df)
        self.assertLess(train.date.max(), val.date.min()); self.assertLess(val.date.max(), test.date.min())
        self.assertFalse(set(train.fixtureId) & set(test.fixtureId))
        e = Encoder().fit(train)
        test.loc[:,'batsman'] = 'unseen'
        cats,nums = e.transform(test)
        self.assertTrue((cats[:,0] == 0).all()); self.assertTrue(np.isfinite(nums).all())
        self.assertNotIn('unseen', e.vocabs['batsman'])

    def test_missing_and_wrapped_coordinates(self):
        df = fixture(); e = Encoder().fit(df)
        df.loc[0,'shot_angle'] = 0; df.loc[1,'shot_angle'] = 360
        df.loc[1,'shot_magnitude'] = df.loc[0,'shot_magnitude']
        df.loc[2,'shot_magnitude'] = -1; df.loc[3,'shot_angle'] = np.nan
        df.loc[4,'shot_magnitude'] = 0
        y = e.targets(df)['joint']
        self.assertEqual(y[0],y[1]); self.assertTrue((y[2:5] == -100).all())
        restored = Encoder.restore(e.state())
        np.testing.assert_equal(e.transform(df)[0],restored.transform(df)[0])

    def test_no_post_outcome_features(self):
        for c in ['shot_type','shot_angle','is_wicket','commentary','runs_scored','fielding_position','control']:
            self.assertNotIn(c, CATEGORICAL)


class FieldTests(unittest.TestCase):
    def test_count_spacing_and_outside_caps(self):
        p = np.ones(N_JOINT) / N_JOINT
        for cap in [0,2,5,9]:
            r = optimize_field(p, [40,95,145], max_outside=cap)
            self.assertEqual(len(r['fielders']),10)
            self.assertLessEqual(r['outside_count'],cap)
            xy = np.array([[f['x'],f['y']] for f in r['fielders']])
            d = np.linalg.norm(xy[:,None]-xy[None,:],axis=-1)
            self.assertTrue((d[np.triu_indices(10,1)] >= 18-1e-8).all())
            self.assertGreaterEqual(r['objective_improvement'], -1e-9)
            self.assertTrue((np.linalg.norm(xy,axis=1) <= 150).all())

    def test_invalid_and_sixes(self):
        with self.assertRaises(ValueError):
            optimize_field(np.zeros(N_JOINT), [40,95,145])
        p = np.zeros((36,7,2)); p[0,6,1] = 1
        r = optimize_field(p,[40,95,145])
        self.assertEqual(r['run_coverage_proxy'],0)
        self.assertEqual(r['catch_opportunity_proxy'],0)

    def test_orientation(self):
        np.testing.assert_allclose(polar_xy(np.array([0,90,270]),1),[[-1,0],[0,-1],[0,1]],atol=1e-12)

    def test_stadium_boundary_constraints(self):
        theta = np.deg2rad(np.arange(360))
        profile = 1 / np.sqrt((np.cos(theta)/100)**2 + (np.sin(theta)/190)**2)
        for cap in [0, 5, 9]:
            result = optimize_field(np.ones(N_JOINT)/N_JOINT, [40,95,210],
                                    boundary_profile=profile, max_outside=cap)
            for points in [result['endpoints'], [[f['x'], f['y']] for f in result['fielders']]]:
                xy = np.array(points)
                self.assertTrue(np.all((xy[:,0]/100)**2+(xy[:,1]/190)**2 <= 1+1e-9))
            self.assertLessEqual(result['outside_count'], cap)
            self.assertGreaterEqual(result['objective_improvement'], -1e-9)
        for invalid in [np.zeros(360), np.ones(20), np.full(360, np.nan)]:
            with self.assertRaises(ValueError):
                optimize_field(np.ones(N_JOINT)/N_JOINT, [40,95,145], boundary_profile=invalid)

if __name__ == '__main__':
    unittest.main()
