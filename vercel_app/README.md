# T20 Fielding Analytics — Vercel edition

Live: https://cricket-fielding-analytics.vercel.app

Production HTTP checks passed for the UI, API health, circular/stadium predictions, invalid-input
rejection, and model-file isolation. See `deployment-verification.json` for the verification record.

Standalone HTML/CSS/JavaScript interface with Plotly and a Flask/NumPy API. PyTorch,
training CSV, pandas, and SciPy are not required on the hosting server. The network is the
existing `artifacts/t20` checkpoint, exported to float32 NumPy arrays without retraining.

## Run locally

From this directory, install `requirements.txt` into a virtual environment and run `python app.py`.
Visit http://127.0.0.1:5050. From the parent project, the existing environment also works:

```sh
.venv/bin/python vercel_app/app.py
```

## Regenerate model/assets

From the parent project, using the training environment:

```sh
.venv/bin/python scripts/export_web_model.py
.venv/bin/python scripts/test_web_runtime.py
```

The export copies the existing optimizer and position-name helper, extracts model arrays,
exports training matchup counts/player traits, and precomputes stadium geometry. Run it after
changing the original model, optimizer, field labels or stadium assets. A source-checkpoint hash
is saved in `model/provenance.json`. The standalone runtime includes no training or model update API.

The current checkpoint does not use pitch-characteristic inputs. The UI states this explicitly.
The score definitions and data limitations are unchanged from the local app. Names describe
approximate fielding regions and mirror with selected batting handedness.

## Deploy

```sh
cd vercel_app
vercel deploy --prod --scope vasudevnair113s-projects
```

Vercel detects Flask from requirements.txt. The public directory serves the UI/assets and
`POST /api/predict` runs the model and optimizer. `GET /api/health` checks runtime readiness.
Only the `vercel_app` folder should be uploaded. The rest of the research workspace is unnecessary.
The team was verified as Hobby (free); usage remains subject to that plan's quotas.

Request format:

```json
{"context":{"batsman":"glenn maxwell","bowler":"jasprit bumrah","batsmanHand":"right","over":10,"inns":1},"settings":{"max_outside":5,"boundary":150}}
```

Validation rejects unsupported inputs, nonfinite values and invalid field constraints.
The API accepts at most 16 KB of JSON. The runtime requires no secrets or external model services.
The supplied model weights remain server-side; prediction outputs and UI metadata are public.

## Verification

`scripts/test_web_runtime.py` checks probability parity against PyTorch across 50 contexts,
including unknown inputs; route availability; model-file isolation; invalid requests; field limits;
and consistency of a default recommended field. Maximum observed probability difference was
3e-7. JavaScript syntax is checked with `node --check vercel_app/public/app.js`.
Browser automation was unavailable during initial deployment, so visual browser QA remains unverified.

Plotly's bundled JavaScript is distributed under its embedded MIT license. Stadium image
attributions and source/license links are retained beside the field. Google Fonts has system-font
fallbacks if blocked.

## Spinning SAC cricket ball

The masthead uses the uploaded cricket-ball GLB with a small curved SAC logo decal above the seam.
Source: `frontend/brand-ball.js`; lazy loader: `public/brand-ball-loader.js`.
Regenerate the optimized model, 512px logo and self-hosted JavaScript bundle from the
project root with `npm ci` and `npm run build:brand`. The original GLB and logo stay unchanged.

The GLB is reduced from 5,504,552 to 1,947,056 bytes and from 129,168 to 30,181 triangles,
preserving the leather mesh and simplifying dense seam loops. The browser renders only a
58–104px canvas (pixel ratio capped at 2), at no more than 30 fps, with one turn every
8 seconds. Loading starts during the intro so the 3D ball is ready when the page appears.
Dragging rotates the ball; after release it pauses briefly, then smoothly returns to the
exact orientation captured when the drag began before automatic rotation resumes. Further
drags during the pause or return can move the ball, but do not change that saved target.
There is no pause control.
Rendering stops when off-screen or when the document is hidden. Reduced-motion preferences
show a stationary 3D ball; the interface does not use a flat logo as a loading fallback.

Model credit is linked in the page footer.
