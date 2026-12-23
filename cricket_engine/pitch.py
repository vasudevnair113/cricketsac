"""User-supplied pitch profiles, joined by venue and date without future backfill."""
import re
import pandas as pd

PITCH_FIELDS = ['pitch_type', 'grass_cover', 'moisture', 'dew_prediction', 'bounce_and_carry']
ALIASES = {
 'sheikh zayed stadium': 'abu dhabi', 'zayed cricket stadium abu dhabi': 'abu dhabi',
 'sheikh zayed cricket stadium abu dhabi': 'abu dhabi',
 'dubai international cricket stadium': 'dubai', 'dubai international cricket stadium dubai': 'dubai',
 'sharjah cricket stadium': 'sharjah', 'sharjah cricket stadium sharjah': 'sharjah',
 'ma chidambaram stadium chepauk chennai': 'chennai', 'ma chidambaram stadium chennai': 'chennai',
 'punjab cricket association is bindra stadium mohali chandigarh': 'mohali',
 'punjab cricket association stadium mohali': 'mohali',
 'bharat ratna shri atal bihari vajpayee ekana cricket stadium lucknow': 'lucknow',
 'ekana international cricket stadium lucknow': 'lucknow',
 'rajiv gandhi international stadium uppal hyderabad': 'hyderabad',
 'rajiv gandhi international stadium hyderabad': 'hyderabad',
 'rajiv gandhi international cricket stadium hyderabad': 'hyderabad',
 'dr y s rajasekhara reddy aca vdca cricket stadium visakhapatnam': 'visakhapatnam',
 'aca vdca stadium visakhapatnam': 'visakhapatnam',
}


def venue_key(value):
    key = re.sub(r'[^a-z0-9]+', ' ', str(value).casefold()).strip()
    return ALIASES.get(key, key)


def load_pitch(path):
    df = pd.read_csv(path)
    required = {'date', 'stadium', *PITCH_FIELDS}
    if required - set(df):
        raise ValueError(f'Missing pitch columns: {sorted(required-set(df))}')
    df['date'] = pd.to_datetime(df['date'], errors='raise').dt.normalize()
    df['venue_key'] = df.stadium.map(venue_key)
    for field in PITCH_FIELDS:
        df[field] = df[field].fillna('<unknown>').astype(str).str.strip().str.casefold()
    unique = df[['date', 'venue_key', *PITCH_FIELDS]].drop_duplicates()
    if unique.duplicated(['date', 'venue_key']).any():
        raise ValueError('Conflicting pitch profiles for the same venue and date.')
    return df.drop_duplicates(['date', 'venue_key']).sort_values('date')


def attach_pitch(deliveries, pitches):
    df = deliveries.copy()
    df['venue_key'] = df.ground.map(venue_key)
    df = df.merge(pitches[['date', 'venue_key', *PITCH_FIELDS]], on=['date', 'venue_key'],
                  how='left', validate='many_to_one', sort=False)
    # The source describes IPL matches, not other matches at the same venue/date.
    ipl = df.competition.astype(str).str.contains(r'\bIPL\b|Indian Premier League', case=False, regex=True, na=False)
    df.loc[~ipl, PITCH_FIELDS] = '<unknown>'
    df[PITCH_FIELDS] = df[PITCH_FIELDS].fillna('<unknown>')
    return df.drop(columns='venue_key')


def latest_profiles(pitches):
    result = {}
    for _, row in pitches.drop_duplicates('venue_key', keep='last').iterrows():
        result[row.venue_key] = {'date': str(row.date.date()), 'stadium': row.stadium,
                                **{f: row[f] for f in PITCH_FIELDS}}
    return result
