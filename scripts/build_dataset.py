"""Convert raw recordings to per-user calibrated windows and print clip counts."""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from aiana.preprocessing import build_dataset, save_npz  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", default="data/raw")
    parser.add_argument("--out", default="data/processed/own.npz")
    parser.add_argument("--users", nargs="+")
    parser.add_argument("--keep-calibration", action="store_true")
    args = parser.parse_args()
    data = build_dataset(args.raw, args.users, args.keep_calibration)
    save_npz(args.out, data)
    gestures = np.unique(data["y"])
    print("user\t" + "\t".join(gestures))
    for user in np.unique(data["user"]):
        counts = [str(np.sum((data["user"] == user) & (data["y"] == g))) for g in gestures]
        print(user + "\t" + "\t".join(counts))
    print(f"Saved {len(data['X'])} windows to {args.out}")


if __name__ == "__main__":
    main()
