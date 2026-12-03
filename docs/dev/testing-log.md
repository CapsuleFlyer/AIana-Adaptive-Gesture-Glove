# Software testing log

Date: 2026-12-03. Environment: the user's Mac (Darwin), repository `.venv`,
Python 3.14.7. Branch: `feature/recognizer-app`. No glove or audio device was used.

**No real glove data yet:** `data/raw/` contains a README and session metadata,
not recordings. All numbers produced so far by this new app/evaluation pipeline
come from fake/synthetic data and are **NOT project performance results**. The
existing committed SignSpeak numbers are separate public-dataset baselines, not
our glove's accuracy. Synthetic scores, including perfect ones, only exercise code.

Each implementation step ran `python scripts/dev.py all` (ruff + pytest) before
its local commit. No push was performed.

| Step/check | Where and input | Observed result |
|---|---|---|
| 1: enrollment conflict checker | Mac; synthetic normalized windows | Lint passed; 41 tests passed |
| 2: controllable PuppetSource | Mac; made-up raw flex and IMU | Lint passed; 43 tests passed |
| 3: fake recording generator and calibrated converter | Mac; temporary CSV fixtures | Lint passed; 45 tests passed |
| 4: speech modes and laptop mapping | Mac; mocked audio, synthesis and keyboard functions; Windows platform branches mocked | Lint passed; 51 tests passed |
| 5: terminal app helpers | Mac; fake calibration, three taught gestures plus idle, sliding live windows; profile round trip | Lint passed; 56 tests passed |
| 6: evaluator | Mac; fake recordings, separate enrollment/test clips | Lint passed; 60 tests passed |
| CLI fake dataset generation | Mac; PuppetSource, 3 users × 8 labels × 6 reps | 144 raw clips; each 100 rows with session metadata and manifest |
| CLI conversion | Same temporary fake data | 108 float32 windows `(108, 64, 11)`; open/fist excluded; six clips per user/gesture |
| CLI LOPO evaluation | 3 fake users; kNN/SVM/RF/prototype and 10 draws per shot count | Completed; metrics CSV, four confusion PNGs and shots curve written |
| CLI single-user evaluation | Same fake data restricted to user01 | Explicitly reported LOPO impossible; completed 5-fold stratified fallback and few-shot output |
| CLI speech | `python scripts/speech_test.py --mode print` | Printed phrases; no synthesis or playback invoked |
| CLI app entry point | `PYTHONPATH=src python -m aiana.app.main --user smoke-check --source fake --speech print`, then `0` | Menu opened and quit successfully; no profile created |
| Plot inspection | Generated shots-curve PNG from fake data | Labels and plotted points render correctly; no performance conclusion drawn |

Command checks used temporary output directories, so no fake metrics overwrote
committed public-dataset results. Reproduce with the Quick start commands in the
root README (use `--reps 6` for a testable 5-shot point).

## Interpretation and remaining checks

- Five total recordings cannot support a 5-shot score plus a separate test clip.
  The evaluator prints a skip reason and records `insufficient_clips`; tests cover
  this boundary. Missing/undefined metrics are not treated as zero error.
- Few-shot here means personalization from scratch on one person's disjoint clips.
  There is no learned embedding or trained base/novel split.
- Idle false-activation rate is measured per recorded clip. It is not the live
  target of false activations per five minutes; the debouncer is not evaluated
  by the offline classifier metrics.
- Buffer/source errors, replay exhaustion, confirmation logic, profile persistence,
  normalization, confidence rejection and trigger timing have software tests.
- Actual Mac `say` synthesis/playback, BlackHole, Windows pyttsx3/VB-CABLE, real key
  presses, serial connection/disconnection and the complete interactive menu flow
  still need hands-on checks. Mock success does not validate devices or OS permissions.
- Firmware compilation, wiring, sensor health, real recordings, unseen-person
  accuracy, thresholds, live-call latency, false triggers, and the live demo remain
  unverified here. USB recovery is manual; live windows have no onset detector.
