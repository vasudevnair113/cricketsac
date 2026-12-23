"""Float32 NumPy forward pass for the saved embedding/MLP model; no training."""
import json
from pathlib import Path
import numpy as np
from optimizer import optimize_field

ROOT = Path(__file__).parent
CONFIG = json.loads((ROOT/'model/config.json').read_text())
ENCODER = CONFIG['encoder']
with np.load(ROOT/'model/weights.npz', allow_pickle=False) as archive:
    WEIGHTS = {k:archive[k] for k in archive.files}


def normalize(value):
    text = str(value or '').strip().casefold()
    return '<unknown>' if text in {'','unknown','not applicable','n/a','null','nan','-'} else text


def predict(context):
    ids = [ENCODER['vocabs'][key].get(normalize(context.get(key)),0) for key in ENCODER['categorical']]
    numeric = np.array([float(context.get('over',1)),float(context.get('inns',1))],dtype=float)
    missing = ~np.isfinite(numeric)
    numeric = np.where(missing,ENCODER['mean'],numeric)
    numeric = np.r_[(numeric-ENCODER['mean'])/ENCODER['std'],missing].astype(np.float32)
    h = np.concatenate([WEIGHTS[f'embeddings.{i}.weight'][value] for i,value in enumerate(ids)]+[numeric])
    for layer in ['body.0','body.3']:
        h = np.maximum(h @ WEIGHTS[layer+'.weight'].T + WEIGHTS[layer+'.bias'],0)
    probs = {}
    for head in ['joint','shot','wicket']:
        logits = (h @ WEIGHTS[f'heads.{head}.weight'].T + WEIGHTS[f'heads.{head}.bias']) / CONFIG['temperatures'][head]
        exp = np.exp(logits-logits.max()); probs[head] = exp / exp.sum()
    return probs, [key for key,value in zip(ENCODER['categorical'],ids) if value==0]


def recommend(payload):
    if not isinstance(payload,dict):
        raise ValueError('Request must be an object.')
    context, settings = payload.get('context',{}), payload.get('settings',{})
    if not isinstance(context,dict) or not isinstance(settings,dict):
        raise ValueError('Context and settings must be objects.')
    allowed = set(ENCODER['categorical']) | {'over','inns'}
    if set(context)-allowed:
        raise ValueError('Unsupported model input.')
    if any(not isinstance(v,(str,int,float)) or isinstance(v,bool) for v in context.values()):
        raise ValueError('Model inputs must be strings or numbers.')
    over, innings = float(context.get('over',10)),float(context.get('inns',1))
    if not np.isfinite(over) or not 1<=over<=20 or innings not in [1,2]:
        raise ValueError('Over must be 1–20 and innings must be 1 or 2.')
    context = {**context,'over':over,'inns':innings}
    ranges = {'boundary':(80,220,150),'inner_fraction':(.3,.8,.4),'max_outside':(0,9,5),
              'reach':(5,40,18),'wicket_weight':(0,10,0),'catch_assumption':(0,1,.15)}
    if set(settings)-set(ranges):
        raise ValueError('Unsupported field setting.')
    validated = {}
    for key,(low,high,default) in ranges.items():
        value = float(settings.get(key,default))
        if not np.isfinite(value) or not low<=value<=high:
            raise ValueError(f'{key} must be between {low} and {high}.')
        if key=='max_outside':
            if value != int(value):
                raise ValueError('Outside limit must be a whole number.')
            value = int(value)
        validated[key]=value
    public = PUBLIC
    overlay = public['overlays'].get(normalize(context.get('ground')))
    if overlay:
        radii = np.array(overlay['radii']); validated['boundary_profile'] = radii * validated['boundary']/radii.mean()
    probabilities,pooled = predict(context)
    result = optimize_field(probabilities['joint'],ENCODER['radial_centers'],batting_hand=context.get('batsmanHand','right'),**validated)
    key = normalize(context.get('batsman'))+'\t'+normalize(context.get('bowler'))
    result.update(context=context, training_matchup_deliveries=CONFIG['support'].get(key,0),
                  pooled_inputs=[v for v in pooled if v!='bowlerHand'],
                  historical_wicket_probability=float(probabilities['wicket'][1]),
                  expected_runs_per_recorded_shot=float(probabilities['joint'].reshape(36,7,2).sum((0,2)) @ np.arange(7)),
                  shot_type_probabilities=dict(zip(ENCODER['shots'],probabilities['shot'].astype(float).tolist())),
                  units='raw CSV units')
    return result

# Vercel serves public/ from its CDN and omits it from the function bundle.
PUBLIC = CONFIG
