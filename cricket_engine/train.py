"""Run: python -m cricket_engine.train --epochs 25"""
import argparse
import copy
import hashlib
import shutil
import json
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from torch.nn import functional as F
from scipy.optimize import minimize_scalar
from sklearn.metrics import roc_auc_score
from .data import Encoder, load_deliveries, split_dates, N_SPATIAL, CATEGORICAL
from .pitch import PITCH_FIELDS, load_pitch, attach_pitch, latest_profiles
from .model import ShotNetwork, probabilities


def metrics(probs, targets):
    result = {}
    for k, p in probs.items():
        y = targets[k]; valid = y >= 0; y = y[valid]; p = p[valid]
        if not len(y):
            continue
        result[k] = {'n': len(y), 'log_loss': float(-np.log(p[np.arange(len(y)),y].clip(1e-12)).mean()),
                     'accuracy': float((p.argmax(1) == y).mean())}
        if k == 'wicket':
            result[k]['brier'] = float(np.mean((p[:,1] - y)**2))
            result[k]['roc_auc'] = float(roc_auc_score(y, p[:,1])) if len(np.unique(y)) == 2 else None
        if k == 'joint':
            spatial = p.reshape(-1, N_SPATIAL, 7, 2).sum((2,3))
            runs = p.reshape(-1, N_SPATIAL, 7, 2).sum((1,3))
            result[k]['spatial_accuracy'] = float((spatial.argmax(1) == y // 14).mean())
            result[k]['runs_mae'] = float(np.abs(runs @ np.arange(7) - (y // 2) % 7).mean())
    return result


def train(csv_path, output, epochs=25, seed=42, pitch_path=None):
    if epochs < 1:
        raise ValueError('epochs must be positive')
    torch.set_num_threads(4)
    torch.manual_seed(seed); np.random.seed(seed)
    df, audit = load_deliveries(csv_path)
    pitches = load_pitch(pitch_path) if pitch_path else None
    if pitches is not None:
        df = attach_pitch(df, pitches)
        audit['pitch_join'] = {'source_rows': len(pitches),
            'matched_deliveries': int((df.pitch_type != '<unknown>').sum()),
            'matched_matches': int(df.loc[df.pitch_type != '<unknown>', 'fixtureId'].nunique()),
            'method': 'Exact normalized venue + match date, IPL only; no future backfill'}
    train_df, val_df, test_df = split_dates(df)
    encoder = Encoder().fit(train_df, CATEGORICAL + (PITCH_FIELDS if pitches is not None else []))
    encoded = [encoder.transform(d) for d in [train_df, val_df, test_df]]
    targets = [encoder.targets(d) for d in [train_df, val_df, test_df]]
    net = ShotNetwork(encoder)
    opt = torch.optim.AdamW(net.parameters(), lr=.001, weight_decay=.001)
    cats, nums = [torch.from_numpy(a) for a in encoded[0]]
    labels = {k: torch.from_numpy(v) for k,v in targets[0].items()}
    best, best_state, stale, history = float('inf'), None, 0, []
    for epoch in range(epochs):
        net.train(); losses = []
        for idx in torch.randperm(len(train_df)).split(1024):
            out = net(cats[idx], nums[idx])
            loss = sum(F.cross_entropy(v, labels[k][idx], ignore_index=-100) * (1 if k == 'joint' else .3)
                       for k,v in out.items() if (labels[k][idx] >= 0).any())
            opt.zero_grad(); loss.backward(); torch.nn.utils.clip_grad_norm_(net.parameters(), 5); opt.step()
            losses.append(float(loss.detach()))
        val = metrics(probabilities(net, encoded[1]), targets[1])
        score = sum(v['log_loss'] * (1 if k == 'joint' else .3) for k,v in val.items())
        history.append({'epoch': epoch+1, 'train_loss': float(np.mean(losses)), 'validation_loss': score})
        print(json.dumps(history[-1]), flush=True)
        if score < best - .001:
            best, best_state, stale = score, copy.deepcopy(net.state_dict()), 0
        else:
            stale += 1
        if stale >= 4:
            break
    net.load_state_dict(best_state)
    # Temperature scaling only on validation; held-out test remains untouched.
    val_p = probabilities(net, encoded[1]); temps = {}
    for k,p in val_p.items():
        valid = targets[1][k] >= 0
        y = targets[1][k][valid]; logp = np.log(p[valid].clip(1e-12))
        def objective(t):
            a = logp / t; a -= a.max(1, keepdims=True)
            return float((np.log(np.exp(a).sum(1)) - a[np.arange(len(y)),y]).mean())
        temps[k] = float(minimize_scalar(objective, bounds=(.5, 3), method='bounded').x) if len(y) else 1.
    test_p = probabilities(net, encoded[2], temps)
    baseline = {}
    for k,p in test_p.items():
        vals = targets[0][k]; counts = np.bincount(vals[vals >= 0], minlength=p.shape[1]) + 1
        baseline[k] = np.broadcast_to(counts / counts.sum(), p.shape)
    audit['splits'] = {name: {'rows':len(d), 'matches':int(d.fixtureId.nunique()),
                             'pitch_matched_rows': int((d.pitch_type != '<unknown>').sum()) if pitches is not None else 0,
                             'from': str(d.date.min().date()), 'to': str(d.date.max().date()),
                             'valid_targets': {k:int((v >= 0).sum()) for k,v in t.items()}}
                       for name,d,t in zip(['train','validation','test'], [train_df,val_df,test_df], targets)}
    report = {'audit': audit, 'test_neural': metrics(test_p, targets[2]),
              'test_training_prior': metrics(baseline, targets[2]), 'temperatures':temps,
              'history':history, 'seed':seed, 'torch_version':str(torch.__version__),
              'limitations':['Joint forecasts condition on recorded positive-distance shots with valid labels.',
                             'Wicket head predicts historical outcomes, not placement-induced wicket changes.',
                             'No calibrated distances, measured trajectories, pitch measurements or full fields.',
                             'Line, length and variation must be supplied as planned delivery attributes.']}
    output = Path(output); output.mkdir(parents=True, exist_ok=True)
    if pitches is not None:
        (output/'pitch_profiles.json').write_text(json.dumps(latest_profiles(pitches), indent=2))
        shutil.copyfile(pitch_path, output/'pitch_characteristics.csv')
        report['limitations'].append('Pitch labels are user-supplied historical annotations; pre-match provenance is unverified.')
    inputs = {'deliveries': str(csv_path), 'pitch_characteristics': str(pitch_path) if pitch_path else None}
    (output/'manifest.json').write_text(json.dumps({'inputs': inputs, 'sha256': {
        k: hashlib.sha256(Path(v).read_bytes()).hexdigest() for k,v in inputs.items() if v},
        'features': encoder.categorical, 'seed': seed}, indent=2))
    (output/'encoder.json').write_text(json.dumps(encoder.state(), indent=2))
    (output/'metrics.json').write_text(json.dumps(report, indent=2))
    torch.save(net.state_dict(), output/'model.pt')
    # Training-only support counts; no held-out outcomes enter inference.
    support = train_df.groupby(['batsman','bowler']).size().reset_index(name='deliveries')
    support.to_csv(output/'matchup_support.csv', index=False)
    print(f'Saved model and evaluation to {output.resolve()}', flush=True)
    print(json.dumps({'neural': report['test_neural'], 'prior': report['test_training_prior']}, indent=2))
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--csv', default='cricket_data.csv'); p.add_argument('--output', default='artifacts/t20')
    p.add_argument('--epochs', type=int, default=25); p.add_argument('--seed', type=int, default=42)
    p.add_argument('--pitch-csv', default='ipl_pitch_characteristics.csv')
    a = p.parse_args(); train(a.csv, a.output, a.epochs, a.seed, a.pitch_csv)

if __name__ == '__main__':
    main()
