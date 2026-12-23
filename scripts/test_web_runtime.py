"""Validate exported inference against PyTorch and exercise production API."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cricket_engine.predict import Engine
from cricket_engine.model import probabilities
sys.path.insert(0,str(ROOT/'vercel_app'))
from inference import predict, recommend, PUBLIC
from app import app

engine=Engine(ROOT/'artifacts/t20')
rng=np.random.default_rng(42)
max_error=0
for i in range(50):
    context={k:str(rng.choice(list(v))) if i%7 else 'unseen input' for k,v in engine.encoder.vocabs.items()}
    context.update(over=int(rng.integers(1,21)),inns=int(rng.integers(1,3)))
    reference=probabilities(engine.net,engine.encoder.transform(pd.DataFrame([context])),engine.report['temperatures'])
    actual,_=predict(context)
    for head in reference:
        np.testing.assert_allclose(actual[head],reference[head][0],atol=3e-6,rtol=2e-5)
        max_error=max(max_error,float(np.max(np.abs(actual[head]-reference[head][0]))))
client=app.test_client()
for path in ['/','/config.json','/app.js','/style.css','/api/health','/assets/fallback_field.svg']:
    assert client.get(path).status_code==200,path
assert client.get('/model/weights.npz').status_code==404
context={'batsman':'glenn maxwell','bowler':'jasprit bumrah','batsmanHand':'right','over':10,'inns':1}
reference=engine.recommend(context)
response=client.post('/api/predict',json={'context':context})
assert response.status_code==200,response.data
actual=response.get_json()
assert [f['name'] for f in actual['fielders']]==[f['name'] for f in reference['fielders']]
np.testing.assert_allclose(actual['run_coverage_proxy'],reference['run_coverage_proxy'],atol=3e-6)
for ground in list(PUBLIC['overlays'])[:3]:
    out=client.post('/api/predict',json={'context':dict(context,ground=ground),'settings':{'max_outside':2}})
    assert out.status_code==200,out.data
    body=out.get_json();assert len(body['fielders'])==10 and body['outside_count']<=2
for body in [[],{'context':[]},{'context':{'over':21}},{'settings':{'max_outside':2.5}},{'settings':{'boundary':float('nan')}},{'settings':{'reach':0}},{'context':{'batsman':{}}}]:
    assert client.post('/api/predict',json=body).status_code==400,body
print(f'PASS: 50-model parity cases, max absolute probability difference {max_error:.2g}; API routes, constraints and invalid inputs.')
