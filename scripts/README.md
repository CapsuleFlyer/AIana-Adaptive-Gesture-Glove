# Scripts

Run from the repository root with the virtual environment active.

| Script | What exists |
|---|---|
| `dev.py` | `all` runs ruff and pytest; `doctor` reports dependencies and serial ports. Install ruff to avoid the helper's lint-skip warning. |
| `reader.py` | Serial rate/drop check; requires the real board. `python scripts/reader.py [COM5]`. |
| `record.py` | Guided 2-second raw CSV recorder with session metadata and manifest. `--source fake` uses the older generic fake reader, which does not model named gestures. |
| `make_fake_data.py` | PuppetSource recordings: open, fist, idle, hello, yes, no, thanks, point. Defaults: 3 users × 5 reps. `--users`, `--reps`, `--out`. Entirely made-up values. |
| `build_manifest.py` | Writes the recording index (`path,user,session,gesture,rep,condition`). |
| `build_dataset.py` | Per-user open/fist calibration, 64-step resampling, `.npz` export and user × gesture counts. `--raw`, `--out`, optional `--users` and `--keep-calibration`. |
| `evaluate.py` | LOPO kNN/SVM/RF/prototype evaluation and 1/3/5-shot personalization. Writes `metrics.csv`, four `confusion_<model>.png` files, and `shots_curve.png`. |
| `speech_test.py` | `--list` lists output devices on Mac/Windows. `--mode mic\|speakers\|print`, optional `--device` override for mic. |
| `download_data.py` | Downloads public SignSpeak data into the ignored external-data folder. |
| `inspect_dataset.py` | Inspects public dataset structure. |
| `run_baselines.py` | Older SignSpeak/synthetic baseline script using its own summary features. Use `--out` with a temporary destination to preserve committed public-dataset results. |

```bash
python scripts/make_fake_data.py --users 3 --reps 6
python scripts/build_dataset.py --raw data/fake_raw --out data/processed/fake.npz
python scripts/evaluate.py --data data/processed/fake.npz --out results/fake
python scripts/speech_test.py --mode print
```

Six or more clips per gesture are needed for a 5-shot test with disjoint test
clips. With the generator's default five reps, the evaluator reports 5-shot as
unavailable. It never evaluates enrollment examples as test examples.

LOPO trains on other people, using the recognizer's `window_features` for all
models. Each person's sensor calibration is prepared from their separate open/fist
clips. If only one user exists, the script explicitly uses five stratified folds
instead (at least five clips per class required). This is not an unseen-user result.

Few-shot enrolls only that held-out user's examples, from scratch, then tests their
remaining recordings. Ten seeded random draws per shot count give mean/std.
There is no trained embedding or base/novel-class experiment. Metrics include
per-user rows, aggregate means and raw draw rows. Accuracy/macro-F1 exclude idle;
false-activation rate is the fraction of idle **clips** producing a gesture, not
false triggers per minute. Confusion plots include rejected predictions. NaN means
no eligible samples, not zero error. No result from fake data measures glove quality.
