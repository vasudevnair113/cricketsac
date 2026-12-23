"""Train-only preprocessing and whole-date, whole-match holdouts."""
import numpy as np
import pandas as pd

CATEGORICAL = ['batsman', 'bowler', 'batsmanHand', 'bowlerHand', 'bowlerType',
               'ground', 'format', 'length', 'line', 'variation']
NUMERIC = ['over', 'inns']
MISSING = {'', 'unknown', 'not applicable', 'n/a', 'null', 'nan', '-'}
N_ANGLES = 12
N_SPATIAL = N_ANGLES * 3
N_JOINT = N_SPATIAL * 7 * 2


def canonical(series):
    s = series.fillna('').astype(str).str.strip().str.casefold()
    return s.mask(s.isin(MISSING), '<unknown>')


def load_deliveries(path):
    df = pd.read_csv(path, low_memory=False)
    required = set(CATEGORICAL + NUMERIC + ['fixtureId', 'matchDate', 'shot_angle',
                   'shot_magnitude', 'runs_scored', 'is_wicket', 'shot_type', 'elevation'])
    if required - set(df):
        raise ValueError(f'Missing columns: {sorted(required - set(df))}')
    original = len(df)
    df = df[df['format'].astype(str).str.contains('T20', case=False, na=False)].copy()
    df['date'] = pd.to_datetime(df['matchDate'], errors='coerce')
    df = df.dropna(subset=['date', 'fixtureId'])
    if 'entry' in df:
        if df['entry'].duplicated().any():
            raise ValueError('Duplicate delivery entry IDs; resolve these before training.')
    # Match date is assigned as a group, so one match cannot cross a split.
    df['date'] = df.groupby('fixtureId')['date'].transform('min')
    df = df.sort_values(['date', 'fixtureId']).reset_index(drop=True)
    return df, {'source_rows': original, 'usable_dated_t20_rows': len(df),
                'excluded_undated_or_non_t20': original - len(df)}


def split_dates(df):
    dates = np.sort(df.date.unique())
    if len(dates) < 10:
        raise ValueError('At least 10 distinct match dates are needed for temporal evaluation.')
    a, b = dates[int(.70 * len(dates))], dates[int(.85 * len(dates))]
    return (df[df.date < a].copy(), df[(df.date >= a) & (df.date < b)].copy(),
            df[df.date >= b].copy())


class Encoder:
    def fit(self, df, categorical=None):
        self.categorical = list(categorical or CATEGORICAL)
        self.vocabs = {}
        for c in self.categorical:
            counts = canonical(df[c]).value_counts()
            self.vocabs[c] = {v: i + 1 for i, v in enumerate(sorted(
                v for v, n in counts.items() if n >= 5 and v != '<unknown>'))}
        nums = df[NUMERIC].apply(pd.to_numeric, errors='coerce').to_numpy(dtype=float, copy=True)
        nums[~np.isfinite(nums)] = np.nan
        self.mean = np.nanmean(nums, axis=0)
        self.std = np.nanstd(nums, axis=0).clip(.01)
        mag = pd.to_numeric(df.shot_magnitude, errors='coerce')
        self.radial_edges = np.unique(np.quantile(mag[np.isfinite(mag) & (mag >= 0)], [1/3, 2/3])).tolist()
        if len(self.radial_edges) != 2:
            raise ValueError('Not enough spatial variation to learn three radial bands.')
        self.shots = sorted(set(canonical(df.shot_type)) - {'<unknown>'})
        self.radial_centers = []
        for k in range(3):
            vals = mag[(mag >= 0) & (np.digitize(mag, self.radial_edges) == k)]
            self.radial_centers.append(float(vals.median()))
        return self

    def transform(self, df):
        cats = np.column_stack([canonical(df[c]).map(self.vocabs[c]).fillna(0).to_numpy(dtype=np.int64, copy=True)
                                for c in self.categorical])
        nums = df[NUMERIC].apply(pd.to_numeric, errors='coerce').to_numpy(dtype=float, copy=True)
        missing = ~np.isfinite(nums)
        nums = np.where(missing, self.mean, nums)
        return cats, np.column_stack(((nums - self.mean) / self.std, missing)).astype(np.float32)

    def targets(self, df):
        angle = pd.to_numeric(df.shot_angle, errors='coerce').to_numpy(dtype=float, copy=True)
        mag = pd.to_numeric(df.shot_magnitude, errors='coerce').to_numpy(dtype=float, copy=True)
        runs = pd.to_numeric(df.runs_scored, errors='coerce').to_numpy(dtype=float, copy=True)
        air = canonical(df.elevation).map({'grounded': 0, 'in the air': 1}).to_numpy(dtype=float, copy=True)
        good = (np.isfinite(angle) & np.isfinite(mag) & (mag > 0) &
                np.isfinite(runs) & (runs >= 0) & (runs <= 6) & (runs == np.floor(runs)) & np.isfinite(air))
        joint = np.full(len(df), -100, np.int64)
        spatial = (np.floor((angle[good] % 360) / 30).astype(int) * 3 +
                   np.digitize(mag[good], self.radial_edges))
        joint[good] = (spatial * 7 + runs[good].astype(int)) * 2 + air[good].astype(int)
        shots = canonical(df.shot_type).map({s:i for i,s in enumerate(self.shots)}).fillna(-100).to_numpy(dtype=np.int64, copy=True)
        wickets = pd.to_numeric(df.is_wicket, errors='coerce')
        wickets = wickets.where(wickets.isin([0, 1]), -100).fillna(-100).to_numpy(dtype=np.int64, copy=True)
        return {'joint': joint, 'shot': shots, 'wicket': wickets}

    def state(self):
        return {'categorical': self.categorical, 'vocabs': self.vocabs, 'mean': self.mean.tolist(), 'std': self.std.tolist(),
                'radial_edges': self.radial_edges, 'radial_centers': self.radial_centers, 'shots': self.shots}

    @classmethod
    def restore(cls, state):
        obj = cls()
        obj.__dict__.update(state)
        obj.categorical = state.get('categorical', list(CATEGORICAL))
        obj.mean, obj.std = np.array(obj.mean), np.array(obj.std)
        return obj
