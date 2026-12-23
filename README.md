# T20 Cricket Fielding Analytics

A Python training and inference project plus a standalone Vercel website.

## Website

The deployable app is in `vercel_app/`.

```sh
.venv/bin/python vercel_app/app.py
```

Visit `http://127.0.0.1:5050`.

Deployment instructions and model export steps are in `vercel_app/README.md`.

## Training and inference

```sh
python -m pip install -r requirements.txt
python -m cricket_engine.train --epochs 25
.venv/bin/python -m cricket_engine.predict --batter 'Glenn Maxwell' --bowler 'Jasprit Bumrah' --over 10
.venv/bin/python -m unittest discover -s tests -v
```

## Key directories

- `cricket_engine/`: data preparation, neural model, training, inference and field optimization.
- `artifacts/t20/`: trained model and exported recommendations.
- `cricket_ground_overlays/`: stadium imagery and metadata used by the ground geometry.
- `scripts/`: web-model export and runtime validation.
- `tests/`: engine, pitch and optimization tests.
- `vercel_app/`: production website and deployed inference API.

`cricket_data.csv` and `cricket_data.original.csv` are the processed and source datasets.
`ipl_pitch_characteristics.csv` contains pitch characteristics. `requirements.lock.txt`
records the installed environment.
