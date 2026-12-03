#!/usr/bin/env python3
"""Create report figures from an NPZ input or an explicitly synthetic pipeline check."""
import argparse
import shutil
import sys
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from aiana.preprocessing import build_dataset, load_npz  # noqa: E402
from evaluate import evaluate  # noqa: E402
from make_fake_data import make_fake_data  # noqa: E402

FAKE_LABEL = "FAKE DATA - PIPELINE CHECK ONLY"
FIGURES = ("confusion_matrix.png", "shots_curve.png", "model_comparison.png")


def _stamp(path):
    image = plt.imread(path)
    fig, ax = plt.subplots(figsize=(image.shape[1] / 150, image.shape[0] / 150), dpi=150)
    ax.imshow(image)
    ax.axis("off")
    ax.text(
        0.5,
        0.5,
        FAKE_LABEL,
        transform=ax.transAxes,
        ha="center",
        va="center",
        rotation=28,
        fontsize=26,
        color="#b42318",
        alpha=0.28,
        weight="bold",
        bbox={"facecolor": "white", "edgecolor": "#b42318", "alpha": 0.72, "pad": 8},
    )
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def _comparison(rows, path):
    summary = [
        row
        for row in rows
        if row.get("protocol") in ("LOPO", "stratified_5fold")
        and row.get("user") == "mean"
        and row.get("shots", "") == ""
    ]
    if not summary:
        raise ValueError("Evaluation did not produce model-comparison rows")
    names = [row["model"] for row in summary]
    accuracy = [row["accuracy"] for row in summary]
    fig, ax = plt.subplots(figsize=(8, 4.8))
    bars = ax.bar(names, accuracy, color=["#5B8FF9", "#61DDAA", "#65789B", "#9270CA"])
    ax.set_ylim(0, 1.12)
    ax.set_ylabel("Accuracy (idle excluded)")
    ax.set_title("Model comparison on evaluation input")
    ax.tick_params(axis="x", rotation=15)
    for bar, value in zip(bars, accuracy):
        label = f"{value:.2f}" if np.isfinite(value) else "unavailable"
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(), label, ha="center", va="bottom")
    fig.tight_layout()
    fig.savefig(path, dpi=180, facecolor="white")
    plt.close(fig)


def make_report_figures(data_path=None, out="docs/report/figures", fake=False):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)

    if fake:
        with tempfile.TemporaryDirectory(prefix="aiana-fake-") as temporary:
            raw = Path(temporary) / "raw"
            make_fake_data(raw, users=3, reps=6)
            data = build_dataset(raw)
            eval_out = Path(temporary) / "evaluation"
            rows = evaluate(data, eval_out)
            shutil.copyfile(eval_out / "confusion_prototype.png", out / "confusion_matrix.png")
            shutil.copyfile(eval_out / "shots_curve.png", out / "shots_curve.png")
    else:
        if data_path is None:
            raise ValueError("Provide --data <npz> or use --fake")
        with tempfile.TemporaryDirectory(prefix="aiana-evaluation-") as temporary:
            rows = evaluate(load_npz(data_path), temporary)
            shutil.copyfile(Path(temporary) / "confusion_prototype.png", out / "confusion_matrix.png")
            shutil.copyfile(Path(temporary) / "shots_curve.png", out / "shots_curve.png")

    _comparison(rows, out / "model_comparison.png")
    if fake:
        for name in FIGURES:
            _stamp(out / name)
        print(f"{FAKE_LABEL}: figures are not glove or project-performance results.")
    print("Wrote " + ", ".join(str(out / name) for name in FIGURES))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--data", type=Path, help="processed dataset .npz")
    source.add_argument("--fake", action="store_true", help="generate synthetic data for pipeline checks")
    parser.add_argument("--out", default="docs/report/figures")
    args = parser.parse_args()
    try:
        make_report_figures(args.data, args.out, args.fake)
    except (FileNotFoundError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
