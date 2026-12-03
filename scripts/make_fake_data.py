"""Write MADE-UP raw recordings for software checks, never glove evaluation."""
import argparse
import json
import sys
from datetime import date
from itertools import islice
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from aiana.acquisition import PuppetSource  # noqa: E402
from build_manifest import build_manifest  # noqa: E402
from record import save_csv  # noqa: E402

GESTURES = ("open", "fist", "idle", "hello", "yes", "no", "thanks", "point")


def make_fake_data(root="data/fake_raw", users=3, reps=5):
    if users < 1 or reps < 1:
        raise ValueError("users and reps must be positive")
    root = Path(root)
    for number in range(1, users + 1):
        user = f"user{number:02d}"
        folder = root / user
        folder.mkdir(parents=True, exist_ok=True)
        source = PuppetSource(user_seed=number, realtime=False)
        stream = source.read_samples()
        for name in GESTURES:
            for rep in range(1, reps + 1):
                source.set_gesture(name)
                save_csv(folder / f"{name}_{rep:03d}.csv", list(islice(stream, 100)))
        meta = dict(user_id=user, session_id="fake-s1", date=str(date.today()), hand="right",
                    condition="normal", refit=False, fw_version=1, rate_hz=50,
                    notes="MADE-UP PuppetSource data. Software tests only; NOT real glove results.")
        (folder / "session.json").write_text(json.dumps(meta, indent=2))
    count = build_manifest(root)
    print(f"Wrote {count} MADE-UP clips under {root}; not real glove data.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--users", type=int, default=3)
    parser.add_argument("--reps", type=int, default=5)
    parser.add_argument("--out", default="data/fake_raw")
    args = parser.parse_args()
    make_fake_data(args.out, args.users, args.reps)


if __name__ == "__main__":
    main()
