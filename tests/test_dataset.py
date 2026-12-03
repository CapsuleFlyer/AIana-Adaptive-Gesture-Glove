import sys
from pathlib import Path

import numpy as np

from aiana.preprocessing import build_dataset, load_csv, load_npz, save_npz

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from make_fake_data import make_fake_data  # noqa: E402


def test_fake_dataset_conversion_and_roundtrip(tmp_path):
    root = tmp_path / "raw"
    make_fake_data(root, users=2, reps=2)
    raw_file = root / "user01" / "hello_001.csv"
    assert load_csv(raw_file).shape == (100, 11)
    assert raw_file.read_text().splitlines()[1].startswith("0,")
    data = build_dataset(root)
    assert data["X"].shape == (24, 64, 11)
    assert data["X"].dtype == np.float32
    assert 0 <= data["X"].min() <= data["X"].max() <= 1
    assert not set(data["y"]) & {"open", "fist"}
    assert set(data["session"]) == {"fake-s1"}
    path = tmp_path / "processed" / "fake.npz"
    save_npz(path, data)
    for key, value in load_npz(path).items():
        np.testing.assert_array_equal(value, data[key])
    assert len(build_dataset(root, users=["user01"], keep_calibration=True)["X"]) == 16


def test_missing_calibration_and_short_clips_are_skipped(tmp_path, capsys):
    make_fake_data(tmp_path, users=2, reps=1)
    (tmp_path / "user01" / "open_001.csv").unlink()
    short = tmp_path / "user02" / "hello_001.csv"
    short.write_text("\n".join(short.read_text().splitlines()[:21]) + "\n")
    data = build_dataset(tmp_path)
    assert len(data["X"]) == 5
    assert set(data["user"]) == {"user02"}
    output = capsys.readouterr().out
    assert "missing usable open calibration" in output and "fewer than 50 rows" in output
