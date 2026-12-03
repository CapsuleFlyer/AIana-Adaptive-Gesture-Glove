"""Convert our recording CSVs to calibrated, fixed-length model windows."""
import csv
import json
import re
from pathlib import Path

import numpy as np

from aiana.acquisition import CHANNEL_NAMES, resample_window
from aiana.models import Normalizer

HEADER = ["timestamp_ms", *CHANNEL_NAMES]


def load_csv(path):
    """Read the frozen CSV format, returning only the eleven raw sensor channels."""
    with open(path, newline="") as handle:
        reader = csv.reader(handle)
        if next(reader, None) != HEADER:
            raise ValueError(f"{path}: expected recording CSV header")
        rows = list(reader)
    if not rows:
        return np.empty((0, 11), dtype=np.float32)
    data = np.asarray(rows, dtype=np.float32)
    if data.ndim != 2 or data.shape[1] != 12 or not np.isfinite(data).all():
        raise ValueError(f"{path}: expected finite timestamp and 11 sensor values per row")
    return data[:, 1:]


def fit_user_normalizer(user_dir):
    calibration = []
    for name in ("open", "fist"):
        clips = []
        for path in sorted(Path(user_dir).glob(f"{name}_*.csv")):
            clip = load_csv(path)
            if len(clip) < 50:
                print(f"Skipping {path}: fewer than 50 rows")
            else:
                clips.append(clip)
        if not clips:
            raise ValueError(f"missing usable {name} calibration")
        calibration.append(np.concatenate(clips))
    return Normalizer().fit(*calibration)


def build_dataset(raw_root, users=None, keep_calibration=False):
    """Normalize each user with their open/fist clips; never mix calibrations."""
    raw_root = Path(raw_root)
    selected = None if users is None else set(users)
    rows = {key: [] for key in ("X", "y", "user", "session", "path")}
    for folder in sorted(p for p in raw_root.iterdir() if p.is_dir()):
        if selected is not None and folder.name not in selected:
            continue
        try:
            normalizer = fit_user_normalizer(folder)
        except ValueError as exc:
            print(f"Skipping user {folder.name}: {exc}")
            continue
        meta_path = folder / "session.json"
        meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
        for path in sorted(folder.glob("*.csv")):
            match = re.fullmatch(r"([a-z0-9-]+)_(\d{3,})\.csv", path.name)
            if not match:
                print(f"Skipping {path}: invalid recording filename")
                continue
            gesture = match.group(1)
            if not keep_calibration and gesture in ("open", "fist"):
                continue
            raw = load_csv(path)
            if len(raw) < 50:
                print(f"Skipping {path}: fewer than 50 rows")
                continue
            rows["X"].append(normalizer.transform(resample_window(raw)))
            rows["y"].append(gesture)
            rows["user"].append(folder.name)
            rows["session"].append(meta.get("session_id", ""))
            rows["path"].append(path.relative_to(raw_root).as_posix())
    return {key: (np.asarray(value, dtype=np.float32).reshape(-1, 64, 11) if key == "X"
                  else np.asarray(value, dtype=str)) for key, value in rows.items()}


def save_npz(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, **data)


def load_npz(path):
    with np.load(path, allow_pickle=False) as data:
        return {key: data[key] for key in data.files}
