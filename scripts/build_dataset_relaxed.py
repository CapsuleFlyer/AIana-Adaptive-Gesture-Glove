#!/usr/bin/env python3
"""Diagnostic build of the real user01 dataset with the 50-count calibration-span guard relaxed.

On our glove a finger moves only ~35-55 counts from open hand to fist, so
aiana.models.Normalizer.fit rejects the calibration (span < 50 counts) and
scripts/build_dataset.py skips the user. This script keeps the same normalization
maths but only requires a span above 1 count, so the real recordings can be
converted and evaluated. It prints the spans it found.

Usage (from the repository root):
    PYTHONPATH=src python scripts/build_dataset_relaxed.py data/processed/own.npz
    PYTHONPATH=src python scripts/evaluate.py --data data/processed/own.npz --out results/own
"""
import collections
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import aiana.models.api as api  # noqa: E402
from aiana.models.conditioning import noise_floor  # noqa: E402
from aiana.preprocessing import dataset as ds  # noqa: E402


def relaxed_fit(self, open_hand, fist):
    """Same as Normalizer.fit, but without the 'span < 50 counts' wiring check."""
    open_hand, fist = np.asarray(open_hand), np.asarray(fist)
    a, b = open_hand[:, :5].mean(0), fist[:, :5].mean(0)
    high = a > b  # per channel: True if the open hand reads higher than the fist
    o = np.where(high, self._level(open_hand, True), self._level(open_hand, False))
    f = np.where(high, self._level(fist, False), self._level(fist, True))
    self.lo, self.hi = np.minimum(o, f), np.maximum(o, f)
    print("calibration span per flex channel (counts):", np.round(self.hi - self.lo, 1))
    if not (self.hi - self.lo > 1).all():
        raise ValueError("a flex channel has no usable calibration span at all")
    raw_open = np.clip((open_hand[:, :5] - self.lo) / (self.hi - self.lo), 0, 1)
    self.noise = noise_floor(raw_open)
    return self


def main(out_path, raw_root="data/raw", users=("user01",)):
    api.Normalizer.fit = relaxed_fit
    data = ds.build_dataset(raw_root, users=list(users))
    print({key: value.shape for key, value in data.items()})
    print(dict(collections.Counter(data["y"])))
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    np.savez(out_path, **data)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
