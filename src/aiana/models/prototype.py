"""Few-example recognition using distances, with no neural network to train."""

import numpy as np

from aiana.conflict import check_conflict

from .api import EnrollResult, Recognizer
from .features import window_features


class PrototypeRecognizer(Recognizer):
    """Teach named gestures, then compare new windows with their examples.

    Re-enrolling a name adds examples. ``prototype`` compares class means;
    ``knn`` averages distances to the nearest k examples within each class.
    Save/load are inherited from Recognizer and preserve examples and settings.
    """

    def __init__(self, threshold=0.8, temperature=None, method="prototype", k=3, conflict_threshold=0.5,
                 scaled=True):
        if not np.isfinite(threshold) or not 0 <= threshold <= 1:
            raise ValueError("threshold must be between 0 and 1")
        if temperature is not None and (not np.isfinite(temperature) or temperature <= 0):
            raise ValueError("temperature must be positive and finite")
        if method not in ("prototype", "knn"):
            raise ValueError("method must be 'prototype' or 'knn'")
        if not isinstance(k, int) or isinstance(k, bool) or k < 1:
            raise ValueError("k must be a positive integer")
        self.conflict_threshold = conflict_threshold
        # scaled=True: distances are measured in units of each feature's own repeat-to-repeat spread,
        # so noisy features (and noisy gestures) stop swamping the stable ones. Old pickles lack the
        # attribute and keep the original behaviour (see _is_scaled).
        self.scaled = scaled
        self.threshold = threshold
        self.temperature = temperature
        self.method = method
        self.k = k
        self.examples = {}
        self.prototypes = {}
        self.radii = {}

    # Scaled units; with ~100 features a typical repeat sits near 10. This floor only matters when the
    # training repeats were almost identical (e.g. synthetic data), where tiny wobbles would look foreign.
    MIN_SCALED_RADIUS = 3.0

    def enroll(self, name, windows):
        """Store feature vectors and recompute this gesture's centre and spread."""
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Gesture name must be a nonempty string")
        features = [window_features(w) for w in windows]
        if not features:
            raise ValueError("Enrollment needs at least one window")
        size = next(iter(self.prototypes.values())).size if self.prototypes else features[0].size
        if any(f.size != size for f in features):
            raise ValueError("All windows must have the same number of channels")
        conflict = check_conflict(name, features, self, self.conflict_threshold)
        examples = np.stack(features)
        if name in self.examples:
            examples = np.concatenate((self.examples[name], examples))
        prototype = examples.mean(axis=0)
        self.examples[name] = examples
        self.prototypes[name] = prototype
        self.radii[name] = float(np.linalg.norm(examples - prototype, axis=1).mean())
        return EnrollResult(True, conflict.nearest, conflict.similarity, conflict.warning)

    def explain(self, window):
        """Return best_gesture, distance, confidence and a machine-readable reason.

        Reasons are accepted, idle, unfamiliar, low_confidence, or no_gestures.
        best_gesture still names the nearest class when a prediction is rejected.
        For knn, distance is the mean of the closest min(k, class size) distances.
        """
        feature = window_features(window)
        if not self.examples:
            return dict(best_gesture=None, distance=None, confidence=0.0, reason="no_gestures")
        if feature.size != next(iter(self.prototypes.values())).size:
            raise ValueError("Window channels must match enrolled windows")

        names = list(self.examples)
        scale, radii = self._spread() if self._is_scaled() else (None, self.radii)
        norm = (lambda v: np.linalg.norm(v / scale, axis=-1)) if scale is not None else (
            lambda v: np.linalg.norm(v, axis=-1))
        distances = []
        for name in names:
            if self.method == "knn":
                nearby = norm(self.examples[name] - feature)
                distance = np.sort(nearby)[:self.k].mean()
            else:
                distance = norm(self.prototypes[name] - feature)
            distances.append(float(distance))
        distances = np.asarray(distances)
        best = int(distances.argmin())
        name, distance = names[best], float(distances[best])

        # Typical within-class spread sets the softmax scale. The floor handles
        # one-example classes, whose radius is zero. Subtraction avoids underflow.
        # In scaled mode the median radius is much smaller and the scale tighter (x0.25), because
        # a few noisy gestures (e.g. a drifting fist) otherwise make every match look uncertain.
        typical = float(np.median(list(radii.values())))
        temperature = self.temperature
        if temperature is None:
            temperature = max(0.25 * typical, 0.05) if scale is not None else max(typical, 0.02)
        scores = np.exp(-(distances - distances[best]) / temperature)
        scores /= scores.sum()
        confidence = float(scores[best])
        order = np.argsort(-scores)[:3]
        candidates = [dict(name=names[i], probability=float(scores[i])) for i in order]

        # Softmax only compares known classes: even a distant stranger can score
        # highly, so we also require it to be near the winning class.
        if scale is not None:
            far = distance > 3 * max(radii[name], 0.25 * typical, self.MIN_SCALED_RADIUS)
        else:
            far = distance > max(3 * self.radii[name], 0.35)
        if name == "idle":
            reason = "idle"
        elif far:
            reason = "unfamiliar"
        elif confidence < self.threshold:
            reason = "low_confidence"
        else:
            reason = "accepted"
        return dict(best_gesture=name, distance=distance, confidence=confidence, reason=reason,
                    candidates=candidates)

    def _is_scaled(self):
        return getattr(self, "scaled", False)

    def _spread(self):
        """(per-feature scale, per-class radius in scaled units); scale is None with too few repeats.

        The scale is the pooled repeat-to-repeat spread of each feature, floored so a feature that
        happened to be perfectly still in training cannot dominate every distance."""
        sets = [e for e in self.examples.values() if len(e) > 1]
        if sum(len(e) - 1 for e in sets) < 2:
            return None, dict(self.radii)
        within = np.concatenate([e - e.mean(axis=0) for e in sets])
        spread = np.sqrt((within ** 2).mean(axis=0))
        scale = np.maximum(spread, max(0.5 * float(np.median(spread)), 0.02))
        radii = {n: float(np.linalg.norm((e - e.mean(axis=0)) / scale, axis=1).mean())
                 for n, e in self.examples.items()}
        return scale, radii

    def predict(self, window):
        result = self.explain(window)
        gesture = result["best_gesture"] if result["reason"] == "accepted" else None
        return gesture, result["confidence"]
