# Tuvo

Tuvo (Second Voice / 2Vo) is a peer-to-peer translator prototype for people
with speaking impediments or heavy accents and the people who want to
understand them better.

This repository contains a dependency-free full-stack demo:

- a Python standard-library HTTP API,
- a vanilla HTML/CSS/JavaScript web app,
- onboarding calibration with three targeted sentences,
- a deterministic Gemma-style correction pipeline,
- feedback-driven daily model-state updates,
- simulated Bluetooth 5.1 wearable controls for record/playback, and
- local seven-state restoration history.

The correction engine is intentionally local and deterministic for the demo. It
models the product flow that would be backed by Gemma/Gemma fine-tuning in a
production system.

## Run locally

```bash
python3 run_tuvo.py
```

Open <http://127.0.0.1:8000>.

## Test

```bash
python3 -m unittest discover -s tests
```

## API

- `GET /api/status` - device, speaker profile, active model state, and recent
  translations.
- `GET /api/onboarding/prompts` - the three calibration prompts.
- `POST /api/onboarding/submit` - submit spoken and corrected calibration
  attempts.
- `POST /api/translate` - translate/correct a spoken text chunk.
- `POST /api/feedback` - accept or correct the previous inference and update the
  daily model state.
- `GET /api/history` - recent model states, translations, feedback, and restore
  policy.
