import csv
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

from aiana.preprocessing import build_dataset, save_npz
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from make_fake_data import make_fake_data  # noqa: E402
from evaluate import REJECTED, few_shot, make_splits, score  # noqa: E402


def test_evaluation_cli_writes_metrics_and_plots(tmp_path):
    raw, out = tmp_path / "raw", tmp_path / "results"
    make_fake_data(raw, users=2, reps=6)
    path = tmp_path / "fake.npz"
    save_npz(path, build_dataset(raw))
    result = subprocess.run([sys.executable, str(ROOT / "scripts" / "evaluate.py"),
                             "--data", str(path), "--out", str(out)],
                            env={**os.environ, "MPLCONFIGDIR": str(tmp_path / "mpl")},
                            capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stderr
    assert "LOPO" in result.stdout and "NOT glove results" in result.stdout
    for model in ("knn", "svm", "random_forest", "prototype"):
        assert (out / f"confusion_{model}.png").stat().st_size > 1000
    assert (out / "shots_curve.png").stat().st_size > 1000
    with (out / "metrics.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    summaries = [r for r in rows if r["protocol"] == "few_shot" and r["user"] == "mean"]
    assert {int(r["shots"]) for r in summaries} == {1, 3, 5}
    assert all(np.isfinite(float(r["accuracy_std"])) for r in summaries)


def test_single_user_fallback_and_split_separation(capsys):
    y = np.array(["hello"] * 6 + ["idle"] * 6)
    protocol, splits = make_splits(y, np.array(["user01"] * 12))
    assert protocol == "stratified_5fold" and len(splits) == 5
    assert "LOPO is impossible" in capsys.readouterr().out
    for _, train, test in splits:
        assert not set(train) & set(test)


def test_five_shots_never_test_enrollment_clips(capsys):
    X = np.full((5, 64, 11), 0.5, dtype=np.float32)
    rows = few_shot(X, np.array(["hello"] * 5), np.array(["user01"] * 5))
    skipped = [r for r in rows if r["shots"] == 5]
    assert len(skipped) == 1 and skipped[0]["status"] == "insufficient_clips"
    assert "keep test clips separate" in capsys.readouterr().out


def test_idle_is_separate_from_accuracy():
    result = score(np.array(["hello", "idle", "idle"]), ["hello", "yes", REJECTED])
    assert result["accuracy"] == 1 and result["false_activation_rate"] == 0.5
    assert result["n_test"] == 1 and result["n_idle"] == 2
