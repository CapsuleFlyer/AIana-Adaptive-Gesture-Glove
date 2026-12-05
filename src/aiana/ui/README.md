# AIana signal studio

Run from the repository root:

```sh
python -m pip install -r requirements.txt
PYTHONPATH=src python -m aiana.ui --source fake --user user01
```

The app opens http://127.0.0.1:8765. For hardware, choose serial in Settings or
launch with `--source serial --port COM5` (use the device path on macOS).

- **Home**: calibration and navigation. Follow the sample-timed open-hand and fist
  prompts. Calibration checks that every finger has a usable motion range.
- **Monitor**: rolling five-second flex ADC, acceleration in g and rotation in deg/s,
  channel toggles, pause/reset, numeric readings, sample rate and drop counts.
- **Train**: teach idle first, then gesture slugs. Choose a spoken phrase or laptop
  action, optionally requiring confirmation. Each repetition has rest, countdown,
  and 100 captured samples. More than five dropped samples fails that repetition.
  Redo individual repetitions, cancel capture or discard only the current session.
- **Process & train**: load, normalize, resample, extract features, build prototypes,
  check conflicts and leave-one-out self-test. Timings are measured on the backend.
  Accuracy is explicitly a self-test on your own recordings, not held-out-user or
  clinical evidence. A class needs at least two examples for its self-test.
- **Interpret**: live rejection reason, top-three relative class probabilities,
  threshold marker, speech toggle/output selection/test, confirmation countdown,
  action history and fake-hand simulation. Three agreeing windows and a 1.5-second
  refractory interval use the existing Debouncer. Probabilities compare known
  classes; distance rejection still applies to unfamiliar movement.
- **Settings**: source/serial port, user, threshold, repetitions and speech rate/output.
  Settings persist per user. Shortcuts 1–4 navigate; Space controls the active mode.

Raw recordings use interface-v1 CSVs in `data/raw/<user>`. Profiles and UI preferences
live in `saved_models/<user>`. Discard affects only the current capture session;
deleting a model gesture retains raw recordings but excludes them from processing.
Calibration clips are excluded from prototype processing. Fake samples are invented and
must not be reported as real glove accuracy. Browser assets work offline with system
font fallbacks. Mic mode requires BlackHole 2ch on macOS or CABLE Input on Windows.

The UI reuses the acquisition sources, Windower, resampling, Normalizer, feature
extractor, PrototypeRecognizer, conflict checker, Debouncer, ActionDispatcher,
speech and profile persistence. No frontend build step or framework is required.

## Report screenshots

```sh
python -m pip install playwright
python -m playwright install chromium
python scripts/ui_screenshots.py
```

This starts an isolated fake server on port 8766, uses a temporary profile, records
idle/hello/point via the API and writes screenshots to `docs/ui/`. It checks browser
errors and captures both 1440×900 and 1280×800 layouts. It is not part of normal tests.

Inspired by the Lexicon Glove workflow (cited in the project README); our own
implementation and design.
