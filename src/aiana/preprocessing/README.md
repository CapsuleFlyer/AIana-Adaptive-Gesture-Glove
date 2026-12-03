# Preprocessing

`dataset.py` converts our raw recording CSVs into model windows:

- `load_csv(path)` checks the frozen header and returns `(T, 11)` raw values.
- `fit_user_normalizer(user_dir)` uses all usable `open_*.csv` and `fist_*.csv` clips.
- `build_dataset(raw_root, users=None, keep_calibration=False)` resamples to 64
  steps with `acquisition.windowing.resample_window`, then normalizes each user.
- `save_npz(path, data)` and `load_npz(path)` save/load arrays without object pickles.

The dict contains `X` float32 `(N, 64, 11)`, string arrays `y`, `user`, `session`,
and relative recording `path`. The frozen required fields remain unchanged; path
adds traceability. Open/fist are calibration-only by default. Clips under 50 rows
and users with missing/unusable calibration are skipped with an explanation.
Malformed gesture CSVs raise a clear error rather than becoming silent bad data.

```bash
python scripts/build_dataset.py --raw data/fake_raw --out data/processed/fake.npz
```

The CLI prints a user × gesture count table. Use `--users user01 user02` to select
people and `--keep-calibration` only when calibration clips should become classes.

`signspeak.py` remains the separate public-dataset loader, producing `(N, 64, 5)`
flex windows. It is not our glove's evaluation. No low-pass filter is implemented.
