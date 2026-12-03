"""Warn when taught shapes overlap; warnings never prevent enrollment."""
from dataclasses import dataclass

import numpy as np


@dataclass
class ConflictResult:
    nearest: str | None = None
    similarity: float = 0.0
    votes_against: int = 0
    warning: str | None = None


def check_conflict(name, new_features, recognizer, threshold=0.5):
    features = np.asarray(new_features, dtype=np.float32)
    own = features.mean(axis=0)
    radius = max(float(np.linalg.norm(features - own, axis=1).mean()), 0.05)
    others = [g for g in recognizer.prototypes if g not in (name, "idle")]
    if name == "idle" or not others:
        return ConflictResult()
    distances = np.array([np.linalg.norm(own - recognizer.prototypes[g]) for g in others])
    nearest = others[int(distances.argmin())]
    similarities = [min(1.0, (radius + max(recognizer.radii[g], 0.05)) / max(d, 1e-12))
                    for g, d in zip(others, distances)]
    # Every new example casts at most one vote against its own class.
    other_distances = np.stack([np.linalg.norm(features - recognizer.prototypes[g], axis=1)
                                for g in others], axis=1)
    winners = other_distances.argmin(axis=1)
    against = other_distances.min(axis=1) < np.linalg.norm(features - own, axis=1)
    votes = int(against.sum())
    warning = None
    similar = int(np.argmax(similarities))
    if similarities[similar] >= threshold:
        nearest = others[similar]
        warning = f"'{name}' is very similar to '{nearest}' ({similarities[similar]:.2f}): they may get mixed up"
    elif votes:
        # Name the class receiving most opposing votes, even if centres are apart.
        nearest = others[int(np.bincount(winners[against], minlength=len(others)).argmax())]
        count = int(((winners == others.index(nearest)) & against).sum())
        warning = f"{count} of {len(features)} examples of '{name}' looked more like '{nearest}'"
    return ConflictResult(nearest, float(similarities[others.index(nearest)]), votes, warning)
