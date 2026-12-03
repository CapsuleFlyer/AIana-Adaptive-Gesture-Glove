#!/usr/bin/env python3
"""Generate the AIana pipeline and enrollment flow diagrams with matplotlib."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "architecture"

COLORS = {
    "hardware": "#DCEBFA",
    "processing": "#F1F3F5",
    "ml": "#E9DDF7",
    "actions": "#DDF2E3",
    "decision": "#FFF0CC",
    "edge": "#344054",
}


def _box(ax, x, y, width, height, text, color, fontsize=12, radius=0.12):
    patch = FancyBboxPatch(
        (x, y),
        width,
        height,
        boxstyle=f"round,pad=0.04,rounding_size={radius}",
        facecolor=color,
        edgecolor=COLORS["edge"],
        linewidth=1.4,
    )
    ax.add_patch(patch)
    ax.text(
        x + width / 2,
        y + height / 2,
        text,
        ha="center",
        va="center",
        fontsize=fontsize,
        wrap=True,
        linespacing=1.25,
    )
    return (x, y, width, height)


def _arrow(ax, start, end, label=None, label_offset=(0, 0), color=None):
    arrow = FancyArrowPatch(
        start,
        end,
        arrowstyle="-|>",
        mutation_scale=16,
        linewidth=1.5,
        color=color or COLORS["edge"],
        connectionstyle="arc3,rad=0",
    )
    ax.add_patch(arrow)
    if label:
        ax.text(
            (start[0] + end[0]) / 2 + label_offset[0],
            (start[1] + end[1]) / 2 + label_offset[1],
            label,
            ha="center",
            va="center",
            fontsize=12,
            bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5},
        )


def _horizontal_link(ax, left, right, y):
    _arrow(ax, (left[0] + left[2], y), (right[0], y))


def _horizontal_link_reverse(ax, right, left, y):
    _arrow(ax, (right[0], y), (left[0] + left[2], y))


def _vertical_link(ax, upper, lower, x):
    _arrow(ax, (x, upper[1]), (x, lower[1] + lower[3]))


def make_pipeline():
    fig, ax = plt.subplots(figsize=(19, 9.5), facecolor="white")
    ax.set_facecolor("white")
    ax.set_xlim(0, 19)
    ax.set_ylim(0, 8.5)
    ax.axis("off")
    ax.set_title(
        "AIana live recognition and action pipeline",
        fontsize=21,
        fontweight="bold",
        fontfamily="DejaVu Sans Mono",
        pad=12,
    )

    w, h = 3.55, 1.35
    xs = [0.65, 5.05, 9.45, 13.85]

    # Row 1 flows left-to-right from glove hardware through stream buffering.
    r1y = 7.0
    glove = _box(ax, xs[0], r1y, w, h, "Glove\n5 flex sensors + MPU6050", COLORS["hardware"])
    esp = _box(ax, xs[1], r1y, w, h, "ESP32\n50 Hz; USB serial\n115200 baud", COLORS["hardware"])
    reader = _box(ax, xs[2], r1y, w, h, "Laptop serial reader\nparse 11 raw\nchannels", COLORS["processing"])
    window = _box(ax, xs[3], r1y, w, h, "Sliding window\n2 s; hop 0.2 s", COLORS["processing"])
    _horizontal_link(ax, glove, esp, r1y + h / 2)
    _horizontal_link(ax, esp, reader, r1y + h / 2)
    _horizontal_link(ax, reader, window, r1y + h / 2)

    # Row 2 flows right-to-left to keep the full chain readable at print size.
    r2y = 4.6
    resample = _box(ax, xs[3], r2y, w, h, "Resample\n64 time steps", COLORS["processing"])
    normalize = _box(
        ax, xs[2], r2y, w, h, "Per-user normalization\nopen-hand / fist\ncalibration", COLORS["processing"]
    )
    features = _box(
        ax, xs[1], r2y, w, h, "Feature vector\n8 segment means\n+ per-channel std", COLORS["ml"]
    )
    recognizer = _box(
        ax,
        xs[0],
        r2y,
        w,
        h,
        "PrototypeRecognizer\nnearest prototype\nsoftmax confidence",
        COLORS["ml"],
    )
    _vertical_link(ax, window, resample, xs[3] + w / 2)
    _horizontal_link_reverse(ax, resample, normalize, r2y + h / 2)
    _horizontal_link_reverse(ax, normalize, features, r2y + h / 2)
    _horizontal_link_reverse(ax, features, recognizer, r2y + h / 2)

    # Row 3 returns to left-to-right action flow.
    r3y = 2.0
    reject = _box(
        ax,
        xs[0],
        r3y,
        w,
        h,
        "Rejection rules\nidle / unfamiliar /\nlow confidence",
        COLORS["decision"],
    )
    debounce = _box(
        ax,
        xs[1],
        r3y,
        w,
        h,
        "Debouncer\n3 consecutive windows\n1.5 s refractory",
        COLORS["ml"],
    )
    dispatcher = _box(ax, xs[2], r3y, w, h, "ActionDispatcher\nphrase or laptop action", COLORS["actions"])
    speech = _box(
        ax,
        xs[3],
        r3y + 0.85,
        w,
        h,
        "Speech\nTTS -> virtual mic\n-> video call",
        COLORS["actions"],
    )
    laptop = _box(
        ax,
        xs[3],
        r3y - 1.15,
        w,
        h,
        "Laptop action\nrisky actions require\nconfirmation",
        COLORS["actions"],
    )
    _vertical_link(ax, recognizer, reject, xs[0] + w / 2)
    _horizontal_link(ax, reject, debounce, r3y + h / 2)
    _horizontal_link(ax, debounce, dispatcher, r3y + h / 2)
    _arrow(ax, (dispatcher[0] + dispatcher[2], r3y + h * 0.72), (speech[0], speech[1] + h / 2))
    _arrow(ax, (dispatcher[0] + dispatcher[2], r3y + h * 0.28), (laptop[0], laptop[1] + h / 2))
    # Legend, with the three required functional color groups.
    legend_y = 0.22
    legend_items = [
        ("Hardware", COLORS["hardware"]),
        ("ML / recognition", COLORS["ml"]),
        ("Actions", COLORS["actions"]),
        ("Signal processing / decisions", COLORS["processing"]),
    ]
    for i, (label, color) in enumerate(legend_items):
        x = 1.15 + i * 4.35
        _box(ax, x, legend_y, 0.42, 0.28, "", color, fontsize=12, radius=0.04)
        ax.text(x + 0.55, legend_y + 0.14, label, va="center", fontsize=12)
    fig.savefig(OUT / "pipeline.png", dpi=300, facecolor="white", bbox_inches="tight")
    plt.close(fig)


def make_enrollment():
    fig, ax = plt.subplots(figsize=(18, 8), facecolor="white")
    ax.set_facecolor("white")
    ax.set_xlim(0, 18)
    ax.set_ylim(0, 7)
    ax.axis("off")
    ax.set_title("Teaching and saving a personalized gesture", fontsize=21, pad=12)

    w, h = 3.05, 1.25
    xs = [0.55, 4.45, 8.35, 12.25]
    y = 5.25
    record = _box(ax, xs[0], y, w, h, "Record 5 examples", COLORS["processing"])
    normalize = _box(ax, xs[1], y, w, h, "Normalize with\nuser calibration", COLORS["processing"])
    features = _box(ax, xs[2], y, w, h, "Extract window\nfeatures", COLORS["ml"])
    checker = _box(ax, xs[3], y, w, h, "Conflict checker\nsimilarity +\nexample votes", COLORS["ml"])
    for left, right in zip((record, normalize, features), (normalize, features, checker)):
        _horizontal_link(ax, left, right, y + h / 2)

    decision = _box(
        ax, 7.45, 1.9, 3.65, 1.2, "Warning?\nReview advisory result", COLORS["decision"]
    )
    keep = _box(ax, 0.35, 0.4, 2.8, 1.25, "Keep candidate", COLORS["decision"])
    link = _box(ax, 3.85, 0.4, 3.2, 1.25, "Link phrase or\nlaptop action", COLORS["actions"])
    saved = _box(ax, 7.75, 0.4, 3.2, 1.25, "Save to user profile", COLORS["actions"])
    reteach = _box(ax, 11.65, 0.4, 2.8, 1.25, "Re-teach\nrecord examples again", COLORS["decision"])
    discard = _box(ax, 15.15, 0.4, 2.5, 1.25, "Discard candidate", COLORS["decision"])

    _arrow(
        ax,
        (checker[0] + checker[2] / 2, checker[1]),
        (decision[0] + decision[2] / 2, decision[1] + decision[3]),
    )
    _arrow(
        ax,
        (checker[0] + checker[2] / 2, checker[1]),
        (keep[0] + keep[2] / 2, keep[1] + keep[3]),
        label="no warning",
        label_offset=(0, 0.25),
    )
    _arrow(
        ax,
        (decision[0] + 0.3, decision[1]),
        (keep[0] + keep[2] / 2, keep[1] + keep[3]),
        label="keep",
        label_offset=(0, 0.24),
    )
    _arrow(
        ax,
        (decision[0] + decision[2] / 2, decision[1]),
        (reteach[0] + reteach[2] / 2, reteach[1] + reteach[3]),
        label="re-teach",
        label_offset=(0.12, 0.25),
    )
    _arrow(
        ax,
        (decision[0] + decision[2] - 0.3, decision[1]),
        (discard[0] + discard[2] / 2, discard[1] + discard[3]),
        label="discard",
        label_offset=(0.15, 0.25),
    )
    _arrow(ax, (keep[0] + keep[2], keep[1] + keep[3] / 2), (link[0], link[1] + link[3] / 2))
    _horizontal_link(ax, link, saved, link[1] + link[3] / 2)

    fig.savefig(OUT / "enrollment.png", dpi=300, facecolor="white", bbox_inches="tight")
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    make_pipeline()
    make_enrollment()
    print(f"Wrote {OUT / 'pipeline.png'} and {OUT / 'enrollment.png'}")


if __name__ == "__main__":
    main()
